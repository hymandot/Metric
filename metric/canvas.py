from dataclasses import replace
from math import hypot

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from metric.geometry import GeometryError, project
from metric.imaging import rectify
from metric.overlay import COLORS, draw_measurement, draw_reference, measurement_display, path, qpoints
from metric.viewport import Viewport


def qt_image(rgb):
    height, width = rgb.shape[:2]
    return QImage(rgb.data, width, height, rgb.strides[0], QImage.Format.Format_RGB888).copy()


def near_segment(position, start, end):
    difference = end - start
    length = difference.x() ** 2 + difference.y() ** 2
    relative = position - start
    ratio = (relative.x() * difference.x() + relative.y() * difference.y()) / length if length else 0
    nearest = start + difference * min(1.0, max(0.0, ratio))
    return hypot(position.x() - nearest.x(), position.y() - nearest.y()) <= 8


class ImageCanvas(QWidget):
    clicked = Signal(object)
    finished = Signal()
    cancelled = Signal()
    removed_point = Signal()
    selected = Signal(object)
    vertex_moved = Signal(str, int, object)
    pointer = Signal(object)
    zoom_changed = Signal(float)
    open_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("ImageCanvas")
        self.setMinimumSize(250, 230)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName("Image canvas")
        self.setAccessibleDescription("Click to place vertices. Scroll to zoom. Hold Space to pan.")
        self.viewport = Viewport()
        self.photo = None
        self.calibration = None
        self.state = None
        self.original = None
        self.rectified = None
        self.rectified_matrix = None
        self.image = None
        self.image_matrix = np.eye(3)
        self.inverse_image_matrix = np.eye(3)
        self.view = "original"
        self.tool = "select"
        self.active_id = None
        self.draft = ()
        self.hover = None
        self.pan_at = None
        self.space = False
        self.drag = None
        self.drag_point = None
        self.displays = {}

    def set_photo(self, photo):
        self.photo = photo
        self.original = qt_image(photo.rgb) if photo else None
        self.calibration = None
        self.rectified = None
        self.rectified_matrix = None
        self.state = None
        self.active_id = None
        self.drag = None
        self.drag_point = None
        self.set_view("original")

    def set_state(self, state, selected):
        if self.state is not state:
            self.displays = {
                annotation.id: measurement_display(annotation, state.calibration, state.unit)
                for annotation in state.annotations
            }
        self.state = state
        self.active_id = selected
        if self.calibration is not state.calibration:
            self.calibration = state.calibration
            self.rectified = None
            self.rectified_matrix = None
            if self.view == "rectified":
                self.set_view(
                    "rectified" if self.calibration and self.calibration.mode == "planar" else "original"
                )
        self.update()

    def set_view(self, view):
        if view == "rectified":
            if self.rectified is None:
                rgb, self.rectified_matrix = rectify(self.photo, self.calibration)
                self.rectified = qt_image(rgb)
            self.image, self.image_matrix = self.rectified, self.rectified_matrix
        else:
            self.image = self.original
            self.image_matrix = self.photo.original_to_preview if self.photo else np.eye(3)
        self.inverse_image_matrix = np.linalg.inv(self.image_matrix)
        self.view = view
        self.hover = None
        self.pointer.emit(None)
        if self.image is not None:
            self.viewport.set_raster(self.image.width(), self.image.height())
        self.refresh_zoom()

    def set_tool(self, name, draft=()):
        self.tool, self.draft = name, tuple(draft)
        self.drag = None
        self.drag_point = None
        self.hover = None
        self.update_cursor()
        self.update()

    def set_draft(self, draft):
        self.draft = tuple(draft)
        self.update()

    def update_cursor(self):
        if self.pan_at is not None:
            cursor = Qt.CursorShape.ClosedHandCursor
        elif self.space or self.tool == "hand":
            cursor = Qt.CursorShape.OpenHandCursor
        elif self.tool == "select":
            cursor = Qt.CursorShape.ArrowCursor
        else:
            cursor = Qt.CursorShape.CrossCursor
        self.setCursor(cursor)

    def resizeEvent(self, event):
        self.viewport.resize(event.size().width(), event.size().height())
        self.refresh_zoom()

    def original_to_screen(self):
        return self.viewport.matrix @ self.image_matrix

    def screen_to_original(self, position, clamp=False):
        if self.photo is None:
            return None
        progress = (
            (position.x() - self.viewport.offset_x) / self.viewport.zoom - 0.5,
            (position.y() - self.viewport.offset_y) / self.viewport.zoom - 0.5,
        )
        view_limits = self.image.width() - 0.5, self.image.height() - 0.5
        if clamp:
            progress = np.clip(progress, (-0.5, -0.5), view_limits)
        elif not all(-0.5 <= value <= limit for value, limit in zip(progress, view_limits, strict=True)):
            return None
        try:
            x, y = project(self.inverse_image_matrix, [progress])[0]
        except GeometryError:
            return None
        return float(np.clip(x, -0.5, self.photo.width - 0.5)), float(
            np.clip(y, -0.5, self.photo.height - 0.5)
        )

    def refresh_zoom(self):
        self.zoom_changed.emit(self.viewport.zoom)
        self.update()

    def fit(self):
        if self.image is not None:
            self.viewport.fit()
            self.refresh_zoom()

    def zoom_by(self, factor):
        if self.image is not None:
            self.viewport.zoom_at(factor)
            self.refresh_zoom()

    def wheelEvent(self, event):
        if self.image is not None and event.angleDelta().y():
            scale = 1.17 ** (event.angleDelta().y() / 120)
            self.viewport.zoom_at(scale, event.position().x(), event.position().y())
            self.refresh_zoom()
            self.pointer.emit(self.screen_to_original(event.position()))
            event.accept()
        else:
            event.ignore()

    def image_rectangle(self):
        viewport = self.viewport
        return QRectF(
            viewport.offset_x,
            viewport.offset_y,
            viewport.raster_w * viewport.zoom,
            viewport.raster_h * viewport.zoom,
        )

    def paintEvent(self, event):
        paint = QPainter(self)
        paint.fillRect(self.rect(), QColor("#10151d"))
        paint.setPen(QPen(QColor("#25303e"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        spacing = 21
        for y in range(10, self.height(), spacing):
            paint.drawPoints(QPolygonF([QPointF(x, y) for x in range(10, self.width(), spacing)]))
        if self.image is None:
            self.paint_empty(paint)
            return
        rectangle = self.image_rectangle()
        paint.fillRect(rectangle.adjusted(-2, -2, 2, 2), QColor("#2e3946"))
        paint.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        paint.drawImage(rectangle, self.image)
        paint.save()
        paint.setClipRect(rectangle)
        paint.setRenderHint(QPainter.RenderHint.Antialiasing)
        matrix = self.original_to_screen()
        if self.calibration and self.tool != "calibration" and self.view == "original":
            draw_reference(paint, matrix, self.calibration.points, 1)
        if self.state:
            ordered = sorted(self.state.annotations, key=lambda item: item.id == self.active_id)
            for annotation in ordered:
                display = self.displays[annotation.id]
                if self.drag and self.drag[0] == annotation.id and self.drag_point is not None:
                    points = list(annotation.points)
                    points[self.drag[1]] = self.drag_point
                    annotation = replace(annotation, points=tuple(points))
                    display = None
                draw_measurement(
                    paint,
                    matrix,
                    annotation,
                    self.calibration,
                    self.state.unit,
                    1,
                    selected=annotation.id == self.active_id,
                    bounds=rectangle.intersected(QRectF(self.rect())),
                    display=display,
                )
        self.paint_draft(paint, matrix)
        paint.restore()

    def paint_empty(self, paint):
        segment = QRectF(0, self.height() / 2 - 48, self.width(), 33)
        font = QFont()
        font.setPixelSize(22)
        font.setWeight(QFont.Weight.DemiBold)
        paint.setFont(font)
        paint.setPen(QColor("#eaf0f6"))
        paint.drawText(segment, Qt.AlignmentFlag.AlignCenter, "Drop an image here")
        font.setPixelSize(13)
        font.setWeight(QFont.Weight.Normal)
        paint.setFont(font)
        paint.setPen(QColor("#a1afc0"))
        paint.drawText(
            segment.translated(0, 40),
            Qt.AlignmentFlag.AlignCenter,
            "Double-click to browse · PNG, JPEG, BMP, TIFF",
        )

    def paint_draft(self, paint, matrix):
        if self.tool == "calibration":
            draw_reference(paint, matrix, self.draft, 1, draft=True)
        if not self.draft:
            return
        if self.tool == "calibration":
            if self.hover is not None:
                points = qpoints(matrix, [self.draft[-1], self.hover])
                path(paint, points, "#ff9052", 1.3, dashed=True)
            return
        color = COLORS.get(self.tool, "#9ed5fc")
        points = qpoints(matrix, self.draft)
        path(paint, points, color, 1.6)
        if self.hover is not None:
            preview = qpoints(matrix, [self.hover])[0]
            path(paint, [points[-1], preview], color, 1.2, dashed=True)
            if self.tool == "polygon" and len(points) > 1:
                path(paint, [preview, points[0]], color, 1.0, dashed=True)
        paint.setPen(QPen(QColor(color), 1.5))
        paint.setBrush(QColor("#12202a"))
        for point in points:
            paint.drawEllipse(point, 3.8, 3.8)

    def hit(self, position):
        if self.state is None:
            return None, None
        matrix = self.original_to_screen()
        ordered = sorted(self.state.annotations, key=lambda item: item.id != self.active_id)
        for annotation in ordered:
            try:
                points = qpoints(matrix, annotation.points)
            except GeometryError:
                continue
            for index, point in enumerate(points):
                if hypot(position.x() - point.x(), position.y() - point.y()) <= 9:
                    return annotation.id, index
            pairs = list(zip(points, points[1:]))
            if annotation.kind == "polygon":
                pairs.append((points[-1], points[0]))
            if any(near_segment(position, first, last) for first, last in pairs):
                return annotation.id, None
        for annotation in ordered:
            if annotation.kind != "polygon":
                continue
            try:
                polygon = QPolygonF(qpoints(matrix, annotation.points))
            except GeometryError:
                continue
            if polygon.containsPoint(position, Qt.FillRule.OddEvenFill):
                return annotation.id, None
        return None, None

    def mousePressEvent(self, event):
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        button = event.button()
        position = event.position()
        if self.image is None:
            return
        if button == Qt.MouseButton.MiddleButton or (
            button == Qt.MouseButton.LeftButton and (self.space or self.tool == "hand")
        ):
            self.pan_at = position
            self.update_cursor()
        elif button == Qt.MouseButton.RightButton:
            self.removed_point.emit()
        elif button == Qt.MouseButton.LeftButton:
            if self.tool == "select":
                annotation, vertex = self.hit(position)
                self.selected.emit(annotation)
                if vertex is not None:
                    self.drag = annotation, vertex, position
                    self.drag_point = None
                elif annotation is None:
                    self.pan_at = position
                    self.update_cursor()
            else:
                point = self.screen_to_original(position)
                if point is not None:
                    self.clicked.emit(point)

    def mouseMoveEvent(self, event):
        position = event.position()
        if self.pan_at is not None:
            delta = position - self.pan_at
            self.viewport.pan(delta.x(), delta.y())
            self.pan_at = position
        if self.drag is not None:
            distance = position - self.drag[2]
            if hypot(distance.x(), distance.y()) >= 2 or self.drag_point is not None:
                self.drag_point = self.screen_to_original(position, clamp=True)
        self.hover = self.screen_to_original(position)
        self.pointer.emit(self.hover)
        if self.draft or self.drag is not None or self.pan_at is not None:
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() in (Qt.MouseButton.LeftButton, Qt.MouseButton.MiddleButton):
            self.pan_at = None
            if self.drag is not None:
                identifier, index, _ = self.drag
                point = self.drag_point
                self.drag, self.drag_point = None, None
                if point is not None:
                    self.vertex_moved.emit(identifier, index, point)
            self.update_cursor()
            self.update()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.image is None:
                self.open_requested.emit()
            elif self.tool in ("polyline", "polygon"):
                self.finished.emit()

    def leaveEvent(self, event):
        self.hover = None
        self.pointer.emit(None)
        self.update()

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Space:
            self.space = True
            self.update_cursor()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.finished.emit()
        elif key == Qt.Key.Key_Escape:
            self.cancelled.emit()
        elif key == Qt.Key.Key_Backspace:
            self.removed_point.emit()
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self.space = False
            self.update_cursor()
        else:
            super().keyReleaseEvent(event)

    def focusOutEvent(self, event):
        self.space = False
        self.update_cursor()
        super().focusOutEvent(event)
