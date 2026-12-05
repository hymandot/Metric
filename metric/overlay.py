from math import atan2, degrees, hypot

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF

from metric.geometry import GeometryError, measure, project, result_label

COLORS = {"line": "#59e0d0", "polyline": "#83bdff", "angle": "#c5a6fa", "polygon": "#ffae6f"}
REFERENCE = "#ff9052"
INVALID = "#ff7789"


def qpoints(matrix, coordinates):
    return [QPointF(x, y) for x, y in project(matrix, coordinates)]


def tinted(color, alpha):
    tint = QColor(color)
    tint.setAlpha(alpha)
    return tint


def label(paint, text, anchor, color, size, bounds=None):
    font = QFont("DejaVu Sans Mono")
    font.setPixelSize(max(8, round(size * 11)))
    font.setWeight(QFont.Weight.DemiBold)
    paint.setFont(font)
    metrics = paint.fontMetrics()
    w, h = metrics.horizontalAdvance(text) + 15 * size, 22 * size
    x, y = anchor.x() - w / 2, anchor.y() - h / 2
    if bounds is not None:
        x = min(max(x, bounds.left() + 3), bounds.right() - w - 3)
        y = min(max(y, bounds.top() + 3), bounds.bottom() - h - 3)
    rect = QRectF(x, y, w, h)
    paint.setPen(QPen(tinted(color, 140), max(1, size * 0.85)))
    paint.setBrush(tinted("#172029", 239))
    paint.drawRoundedRect(rect, 5 * size, 5 * size)
    paint.setPen(QColor(color))
    paint.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


def center(points):
    return QPointF(sum(p.x() for p in points) / len(points), sum(p.y() for p in points) / len(points))


def path(paint, points, color, width, *, kind="", dashed=False, fill=0):
    pen = QPen(
        QColor(color),
        width,
        Qt.PenStyle.DashLine if dashed else Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    paint.setPen(pen)
    paint.setBrush(tinted(color, fill) if fill else Qt.BrushStyle.NoBrush)
    if kind == "polygon" and len(points) > 2:
        paint.drawPolygon(QPolygonF(points))
    elif len(points) >= 2:
        paint.drawPolyline(QPolygonF(points))
    if kind == "angle" and len(points) == 3:
        first, vertex, last = points
        left, right = first - vertex, last - vertex
        radius = min(hypot(left.x(), left.y()), hypot(right.x(), right.y())) * 0.27
        if radius > 2:
            start = degrees(atan2(-left.y(), left.x()))
            end = degrees(atan2(-right.y(), right.x()))
            span = (end - start + 180) % 360 - 180
            paint.drawArc(
                QRectF(vertex.x() - radius, vertex.y() - radius, radius * 2, radius * 2),
                round(start * 16),
                round(span * 16),
            )


def draw_reference(paint, matrix, coordinates, size, *, draft=False):
    if not coordinates:
        return
    try:
        points = qpoints(matrix, coordinates)
    except GeometryError:
        return
    path(
        paint,
        points,
        tinted(REFERENCE, 220),
        size * 1.35,
        kind="polygon" if len(points) == 4 else "",
        dashed=True,
    )
    for index, point in enumerate(points, 1):
        paint.setPen(QPen(QColor(REFERENCE), size * 1.5))
        paint.setBrush(QColor("#24303a"))
        paint.drawRoundedRect(
            QRectF(point.x() - size * 4, point.y() - size * 4, size * 8, size * 8), size * 1.5, size * 1.5
        )
        if draft:
            label(paint, str(index), point + QPointF(0, -size * 15), REFERENCE, size)


def measurement_display(annotation, calibration, unit):
    color = COLORS[annotation.kind]
    try:
        result = measure(calibration, annotation.kind, annotation.points)
        text = result_label(result, annotation.kind, unit)
        if result.outside:
            text += "  !"
    except GeometryError:
        color, text = INVALID, "Invalid"
    return color, text


def draw_measurement(
    paint,
    matrix,
    annotation,
    calibration,
    unit,
    size,
    *,
    selected=False,
    bounds=None,
    export=False,
    display=None,
):
    try:
        points = qpoints(matrix, annotation.points)
    except GeometryError:
        return
    color, text = display or measurement_display(annotation, calibration, unit)
    if export:
        name = annotation.name if len(annotation.name) <= 23 else annotation.name[:21] + "…"
        text = f"{name} · {text}"
    paint.setRenderHint(QPainter.RenderHint.Antialiasing)
    path(paint, points, tinted("#11181e", 180), size * 4.0, kind=annotation.kind)
    path(
        paint,
        points,
        color,
        size * (2 if selected else 1.6),
        kind=annotation.kind,
        fill=35 if selected and annotation.kind == "polygon" else 12 if annotation.kind == "polygon" else 0,
    )
    for point in points:
        paint.setPen(QPen(QColor(color), size * 1.4))
        paint.setBrush(QColor("#152027") if selected else QColor(color))
        radius = size * (3.4 if selected else 2.1)
        paint.drawEllipse(point, radius, radius)
    if annotation.kind == "angle":
        anchor = points[1] + QPointF(41 * size, 17 * size)
    elif annotation.kind == "polygon":
        anchor = center(points)
    else:
        anchor = center(points) + QPointF(0, -16 * size)
    if bounds is None or bounds.contains(anchor):
        label(paint, text, anchor, color, size, bounds)
