from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from metric.icons import icon


def caption(text="", style="muted", *, wrap=False):
    label = QLabel(text)
    label.setObjectName(style)
    label.setWordWrap(wrap)
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


def frame(style, layout_type=QHBoxLayout, margins=(0, 0, 0, 0), spacing=0):
    panel = QFrame()
    panel.setObjectName(style)
    layout = layout_type(panel)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return panel, layout


def rule(vertical=False):
    line = QFrame()
    line.setObjectName("vert" if vertical else "line")
    return line


def button(text="", glyph=None, *, style="", tip=None, color="#a9b5c5", height=33):
    control = QPushButton(text)
    control.setObjectName(style)
    control.setFixedHeight(height)
    if glyph:
        control.setIcon(icon(glyph, color))
        control.setIconSize(QSize(16, 16))
    if tip:
        control.setToolTip(tip)
    if not text:
        control.setAccessibleName(tip or glyph)
    return control


def graphic(glyph, color, size):
    label = QLabel()
    label.setPixmap(icon(glyph, color, size).pixmap(QSize(size, size)))
    label.setFixedSize(size, size)
    return label


def tone(control, value):
    if control.property("tone") != value:
        control.setProperty("tone", value)
        control.style().unpolish(control)
        control.style().polish(control)


def tool_row(name, title, key, color):
    control = button(title, name, style="tool", tip=f"{title} ({key})", color=color, height=39)
    control.setCheckable(True)
    row = QHBoxLayout(control)
    row.setContentsMargins(0, 0, 10, 0)
    row.addStretch()
    badge = caption(key, "key")
    badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
    badge.setFixedSize(20, 19)
    badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    row.addWidget(badge)
    return control


class ComboBox(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(
            QPen(
                QColor("#aebccc"),
                1.15,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
                Qt.PenJoinStyle.RoundJoin,
            )
        )
        x, y = self.width() - 10.5, self.height() / 2.0
        painter.drawPolyline(QPolygonF([QPointF(x - 3, y - 1), QPointF(x, y + 2), QPointF(x + 3, y - 1)]))
        painter.end()


class ElidedLabel(QLabel):
    def __init__(self, value, style):
        super().__init__(value)
        self.value = value
        self.setObjectName(style)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def set_value(self, value):
        self.value = value
        self.setText(self.fontMetrics().elidedText(value, Qt.TextElideMode.ElideRight, self.width()))

    def resizeEvent(self, event):
        self.set_value(self.value)
        super().resizeEvent(event)


class MeasurementCard(QPushButton):
    def __init__(self, annotation, color, value, detail):
        super().__init__()
        self.setObjectName("card")
        self.setFixedHeight(58)
        self.setCheckable(True)
        self.setAccessibleName(f"{annotation.name}, {value}, {detail}")
        self.setToolTip(f"{annotation.name} · {value}\n{detail}")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(9, 6, 9, 6)
        outer.setSpacing(8)
        glyph, layout = frame("glyph")
        glyph.setStyleSheet(
            "QFrame#glyph {background:#151e29; border:1px solid #334053; border-radius:6px;}"
        )
        glyph.setFixedSize(29, 29)
        layout.addWidget(graphic(annotation.kind, color, 15), 0, Qt.AlignmentFlag.AlignCenter)
        outer.addWidget(glyph)
        column = QVBoxLayout()
        column.setSpacing(2)
        column.addWidget(ElidedLabel(annotation.name, "cardName"))
        column.addWidget(ElidedLabel(detail, "cardDetail"))
        outer.addLayout(column, 1)
        number = caption(value, "metricValue")
        number.setStyleSheet(f"color: {color};")
        outer.addWidget(number, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        glyph.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        for label in self.findChildren(QLabel):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


class EditAnnotation(QDialog):
    def __init__(self, annotation, parent):
        super().__init__(parent)
        self.setWindowTitle("Edit measurement")
        self.resize(400, min(520, 200 + len(annotation.points) * 29))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        title = caption("Measurement name", "subTitle")
        self.name = QLineEdit(annotation.name)
        self.name.setMaxLength(80)
        title.setBuddy(self.name)
        layout.addWidget(title)
        layout.addWidget(self.name)
        layout.addWidget(caption("Vertices in oriented source-image pixels", "muted"))
        self.table = QTableWidget(len(annotation.points), 2)
        self.table.setAccessibleName("Vertex coordinates")
        self.table.setHorizontalHeaderLabels(("X (px)", "Y (px)"))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        for row, point in enumerate(annotation.points):
            for column, coordinate in enumerate(point):
                self.table.setItem(row, column, QTableWidgetItem(format(coordinate, ".17g")))
        layout.addWidget(self.table, 1)
        self.error = caption("", "status", wrap=True)
        tone(self.error, "warning")
        self.error.hide()
        layout.addWidget(self.error)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

    def coordinates(self):
        return [
            tuple(float(self.table.item(row, column).text()) for column in range(2))
            for row in range(self.table.rowCount())
        ]

    def show_error(self, message):
        self.error.setText(message)
        self.error.show()
