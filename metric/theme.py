from PySide6.QtGui import QColor, QFont, QPalette

STYLE = """
QWidget { color: #e8edf4; }
QMainWindow, QDialog, QMessageBox { background: #141a23; }
QLabel { background: transparent; }
QFrame#top { background: #181f29; border-bottom: 1px solid #2a3442; }
QFrame#left { background: #171e28; border-right: 1px solid #2a3442; }
QFrame#right { background: #181f29; border-left: 1px solid #2a3442; }
QFrame#stagebar, QFrame#statusbar { background: #171e27; }
QFrame#stagebar { border-bottom: 1px solid #2a3442; }
QFrame#statusbar { border-top: 1px solid #2a3442; }
QFrame#line { background: #2b3645; max-height: 1px; min-height: 1px; }
QFrame#vert { background: #303b4b; max-width: 1px; min-width: 1px; }
QFrame#calcard, QFrame#planarNote { background: #1e2733; border: 1px solid #303d4d; border-radius: 9px; }
QFrame#tabs { background: #10161e; border: 1px solid #2d3847; border-radius: 7px; }
QFrame#mark { background: #ff9a57; border-radius: 9px; }
QLabel#brand { font-size: 24px; font-weight: 750; letter-spacing: -0.5px; }
QLabel#brandSub { color: #a4b2c3; font-size: 10px; font-weight: 600; }
QLabel#filename { color: #e0e8f2; font-size: 13px; font-weight: 650; }
QLabel#muted, QLabel#cardDetail { color: #a4b2c3; font-size: 11px; }
QLabel#section { color: #a1afc0; font-size: 10px; font-weight: 750; letter-spacing: 1px; }
QLabel#title { font-size: 16px; font-weight: 750; }
QLabel#stageTitle { font-size: 13px; font-weight: 700; }
QLabel#subTitle, QLabel#cardName { font-size: 12px; font-weight: 650; }
QLabel#metricValue { font-size: 12px; font-weight: 750; }
QLabel#chip { border-radius: 5px; padding: 3px 6px; font-size: 10px; font-weight: 700; }
QLabel#chip[tone="success"] { color: #74dfba; background: #1e3b36; }
QLabel#chip[tone="active"] { color: #ffc098; background: #503628; }
QLabel#chip[tone="muted"] { color: #b2c0d0; background: #303c4d; }
QLabel#key { color: #aebccd; background: #222c3a; border: 1px solid #354355; border-radius: 4px; font-size: 10px; }
QLabel#status { color: #b1bdcb; font-size: 11px; }
QLabel#status[tone="warning"] { color: #ffc393; }
QLabel#status[tone="success"] { color: #80ddbc; }
QPushButton, QToolButton {
    background: #222b38; color: #e8edf4; border: 1px solid #354152;
    border-radius: 6px; padding: 0 10px; font-weight: 650;
}
QPushButton:hover, QToolButton:hover { background: #303c4c; border-color: #506078; }
QPushButton:pressed, QToolButton:pressed { background: #3a485b; }
QPushButton:focus, QToolButton:focus, QLineEdit:focus, QComboBox:focus {
    border: 1px solid #ffab73;
}
QPushButton:disabled, QToolButton:disabled { color: #8995a5; background: #202834; border-color: #293442; }
QPushButton#primary { background: #ff9a57; color: #1c1820; border-color: #ff9a57; font-weight: 750; }
QPushButton#primary:hover { background: #ffb079; border-color: #ffb079; }
QPushButton#primary:pressed { background: #f88540; }
QPushButton#primary:disabled { background: #34303a; color: #ab9b97; border-color: #51414a; }
QPushButton#primary::menu-indicator { width: 0px; }
QPushButton#iconButton { padding: 0; min-width: 29px; }
QPushButton#fitButton { padding: 0 8px; }
QPushButton#tab { border: 1px solid transparent; background: transparent; padding: 0 9px; color: #a6b3c3; }
QPushButton#tab:hover { color: #edf2f8; background: #252f3d; }
QPushButton#tab:checked { color: #f5f7fb; background: #2a3545; border-color: #3b485b; }
QPushButton#tab:disabled { color: #8793a3; }
QPushButton#tool, QPushButton#utility {
    text-align: left; background: transparent; border: 1px solid transparent;
    padding: 0 9px; color: #c7d1de;
}
QPushButton#tool:hover, QPushButton#utility:hover { background: #24303f; }
QPushButton#tool:checked { color: #ffbc92; background: #392f2d; border-color: #594037; }
QPushButton#tool:disabled { color: #8491a2; }
QPushButton#tool:focus, QPushButton#utility:focus { border-color: #ffab73; }
QPushButton#card { text-align: left; background: #1e2734; border: 1px solid #303c4d; padding: 0; }
QPushButton#card:hover { background: #243141; border-color: #43536b; }
QPushButton#card:checked { background: #253140; border-color: #596c83; }
QPushButton#card:focus { border-color: #ffab73; }
QLineEdit, QComboBox {
    padding: 0 7px; min-height: 28px; background: #151d27; border: 1px solid #3a485b;
    border-radius: 5px; selection-background-color: #fb9b61; selection-color: #181a20;
}
QLineEdit:read-only { color: #becad8; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 20px; border-left: 1px solid #374454; }
QComboBox QAbstractItemView, QMenu { background: #232e3c; border: 1px solid #414f64; padding: 5px; selection-background-color: #3b485b; }
QMenu::item { padding: 7px 21px 7px 9px; border-radius: 4px; }
QMenu::item:selected { background: #3a485d; }
QMenu::item:disabled { color: #8d99a8; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QScrollBar:vertical { width: 8px; background: #1a232e; margin: 0; border: none; }
QScrollBar::handle:vertical { background: #465469; min-height: 26px; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
QTableWidget { background: #19212c; border: 1px solid #354456; gridline-color: #354456; }
QHeaderView::section { background: #263445; color: #e4ecf7; border: 1px solid #354456; padding: 5px; }
QToolTip { color: #f0f3f8; background: #283545; border: 1px solid #54637a; padding: 5px; }
"""


def configure(app):
    app.setStyle("Fusion")
    palette = QPalette()
    for role, color in {
        QPalette.ColorRole.Window: "#181f29",
        QPalette.ColorRole.WindowText: "#e8edf4",
        QPalette.ColorRole.Base: "#151d27",
        QPalette.ColorRole.AlternateBase: "#222d3a",
        QPalette.ColorRole.Text: "#e8edf4",
        QPalette.ColorRole.Button: "#222b38",
        QPalette.ColorRole.ButtonText: "#e8edf4",
        QPalette.ColorRole.Highlight: "#fda36b",
        QPalette.ColorRole.HighlightedText: "#181b22",
        QPalette.ColorRole.PlaceholderText: "#a4afbe",
    }.items():
        palette.setColor(role, QColor(color))
    app.setPalette(palette)
    font = QFont("Segoe UI, DejaVu Sans")
    font.setPixelSize(13)
    app.setFont(font)
    app.setStyleSheet(STYLE)
