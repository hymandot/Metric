from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF


def icon(name, color="#a9b5c5", size=18):
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    paint = QPainter(pixmap)
    paint.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint.scale(size / 24, size / 24)
    paint.setPen(
        QPen(QColor(color), 1.65, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    )

    def stroke(*coordinates):
        paint.drawPolyline(QPolygonF([QPointF(x, y) for x, y in coordinates]))

    def dot(x, y, radius=1.6):
        paint.setBrush(QColor(color))
        paint.drawEllipse(QPointF(x, y), radius, radius)
        paint.setBrush(Qt.BrushStyle.NoBrush)

    if name == "metric":
        stroke((3, 18), (3, 7), (7.5, 11.5), (12, 7), (12, 18))
        stroke((16, 16), (20.5, 11.5))
        dot(16, 16, 1)
        dot(20.5, 11.5, 1)
    elif name == "folder":
        stroke((3, 19), (3, 5), (9, 5), (11, 8), (20, 8), (20, 10))
        stroke((3, 19), (6.5, 10), (22, 10), (19, 19), (3, 19))
    elif name == "save":
        stroke((5, 3), (16, 3), (21, 8), (21, 21), (3, 21), (3, 3), (5, 3))
        stroke((7, 3), (7, 9), (16, 9), (16, 3))
        stroke((7, 21), (7, 14), (17, 14), (17, 21))
    elif name == "export":
        stroke((4, 14), (4, 20), (20, 20), (20, 14))
        stroke((12, 3), (12, 15))
        stroke((7.5, 10.5), (12, 15), (16.5, 10.5))
    elif name in ("undo", "redo"):
        if name == "redo":
            paint.translate(24, 0)
            paint.scale(-1, 1)
        stroke((9, 5), (4, 10), (9, 15))
        paint.drawArc(QRectF(5.5, 10, 14.5, 12), 0, 180 * 16)
    elif name == "select":
        stroke((5, 3), (18, 12), (12, 13), (9, 20), (5, 3))
    elif name == "hand":
        stroke(
            (6, 12),
            (6, 6),
            (9, 5),
            (9, 10),
            (9, 3),
            (12, 3),
            (12, 10),
            (12, 4),
            (15, 4),
            (15, 11),
            (15, 6),
            (18, 7),
            (18, 14),
            (16, 20),
            (9, 20),
            (4, 13),
            (5, 11),
            (8, 14),
        )
    elif name == "line":
        stroke((5, 18), (19, 6))
        dot(5, 18)
        dot(19, 6)
    elif name == "polyline":
        stroke((3.5, 18), (8.5, 8), (15, 15), (20.5, 5))
        for x, y in ((3.5, 18), (8.5, 8), (15, 15), (20.5, 5)):
            dot(x, y, 1.25)
    elif name == "angle":
        stroke((5, 5), (5, 19), (19, 19))
        paint.drawArc(QRectF(-3, 11, 16, 16), 0, 90 * 16)
    elif name == "polygon":
        stroke((6, 4), (17, 4), (21, 11), (15, 20), (4, 16), (6, 4))
        for x, y in ((6, 4), (17, 4), (21, 11), (15, 20), (4, 16)):
            dot(x, y, 1.12)
    elif name in ("calibration", "fit"):
        inset = 4 if name == "calibration" else 3
        for direction_x, direction_y, x, y in (
            (1, 1, inset, inset),
            (-1, 1, 24 - inset, inset),
            (-1, -1, 24 - inset, 24 - inset),
            (1, -1, inset, 24 - inset),
        ):
            stroke((x + 5 * direction_x, y), (x, y), (x, y + 5 * direction_y))
        if name == "calibration":
            stroke((8, 12), (16, 12))
            stroke((12, 8), (12, 16))
    elif name == "image":
        paint.drawRoundedRect(QRectF(3, 4, 18, 16), 2, 2)
        stroke((4, 17), (9, 12), (13, 16), (16, 13), (20, 17))
        dot(15.5, 8.5, 1.2)
    elif name == "rectified":
        stroke((4, 6), (20, 6), (20, 18), (4, 18), (4, 6))
        stroke((9, 6), (9, 18))
        stroke((15, 6), (15, 18))
        stroke((4, 12), (20, 12))
    elif name in ("plus", "minus"):
        stroke((5, 12), (19, 12))
        if name == "plus":
            stroke((12, 5), (12, 19))
    elif name == "check":
        stroke((5, 12.5), (10, 17), (19, 7))
    elif name == "chevron":
        stroke((6, 9), (12, 15), (18, 9))
    elif name == "trash":
        stroke((4, 7), (20, 7))
        stroke((9, 7), (9, 4), (15, 4), (15, 7))
        stroke((6, 7), (7, 21), (17, 21), (18, 7))
        stroke((10, 10), (10, 17))
        stroke((14, 10), (14, 17))
    elif name == "edit":
        stroke((5, 15), (16, 4), (20, 8), (9, 19), (4, 20), (5, 15))
        stroke((14, 6), (18, 10))
    elif name == "help":
        paint.drawEllipse(QRectF(3, 3, 18, 18))
        paint.drawArc(QRectF(9, 6, 6, 7), 0, 210 * 16)
        stroke((15, 9.5), (12, 13), (12, 14))
        dot(12, 17, 0.7)
    elif name == "clock":
        paint.drawEllipse(QRectF(3, 3, 18, 18))
        stroke((12, 6), (12, 12), (16, 14))
    elif name == "file":
        stroke((5, 3), (14, 3), (19, 8), (19, 21), (5, 21), (5, 3))
        stroke((14, 3), (14, 8), (19, 8))
        stroke((8, 12), (16, 12))
        stroke((8, 16), (14, 16))
    elif name == "grid":
        for x in (4, 13):
            for y in (4, 13):
                paint.drawRoundedRect(QRectF(x, y, 7, 7), 1, 1)
    paint.end()
    return QIcon(pixmap)
