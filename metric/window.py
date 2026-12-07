from collections import Counter
from dataclasses import replace
from math import hypot
from pathlib import Path
from time import perf_counter

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from metric.canvas import ImageCanvas
from metric.exporting import export_csv
from metric.geometry import KINDS, UNITS, GeometryError, calibrate, format_value, measure, result_label
from metric.icons import icon
from metric.imaging import ImageError, load_photo
from metric.overlay import COLORS, INVALID, REFERENCE
from metric.png_export import export_png
from metric.sample import sample_project
from metric.session import (
    MAX_ANNOTATIONS,
    Annotation,
    History,
    RelinkRequired,
    SessionError,
    check_points,
    read_session,
    save_session,
)
from metric.widgets import (
    ComboBox,
    EditAnnotation,
    ElidedLabel,
    MeasurementCard,
    button,
    caption,
    frame,
    graphic,
    rule,
    tone,
    tool_row,
)

IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.jpe *.bmp *.tiff *.tif);;All files (*)"
SESSION_FILTER = "Metric sessions (*.metric.json);;JSON files (*.json)"
TOOLS = (
    ("select", "Select", "V", "#b4c3d6"),
    ("hand", "Pan", "H", "#b4c3d6"),
    ("line", "Line", "L", COLORS["line"]),
    ("polyline", "Polyline", "P", COLORS["polyline"]),
    ("angle", "Angle", "A", COLORS["angle"]),
    ("polygon", "Polygon", "G", COLORS["polygon"]),
)
KIND_NAMES = {key: title for key, title, _, _ in TOOLS}


class MainWindow(QMainWindow):
    def __init__(self, *, sample=True):
        super().__init__()
        self.setWindowTitle("Metric — Precision Image Measurement")
        self.setWindowIcon(icon("metric", "#ff9a57", 28))
        self.setMinimumSize(920, 660)
        self.resize(1392, 872)
        self.setAcceptDrops(True)
        self.history = History()
        self.photo = None
        self.sample = False
        self.session_path = None
        self.saved_state = self.state
        self.selection = None
        self.tool = "select"
        self.calibration_mode = "planar"
        self.draft = []
        self.message = ""
        self.message_tone = ""
        self.cards = {}
        self.cards_state = None
        self.last_folder = str(Path.home())
        self.shortcuts = []
        self.build()
        self.bind()
        if sample:
            self.open_sample()
        else:
            self.refresh()

    @property
    def state(self):
        return self.history.state

    @property
    def annotation(self):
        return next((item for item in self.state.annotations if item.id == self.selection), None)

    def build(self):
        root = QWidget()
        shell = QVBoxLayout(root)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)
        self.setCentralWidget(root)
        shell.addWidget(self.header())
        main = QHBoxLayout()
        main.setSpacing(0)
        main.addWidget(self.left_panel())
        main.addWidget(self.workspace(), 1)
        main.addWidget(self.inspector())
        shell.addLayout(main, 1)
        shell.addWidget(self.footer())

    def header(self):
        top, layout = frame("top", margins=(16, 0, 16, 0), spacing=10)
        top.setFixedHeight(68)
        mark, glyph = frame("mark")
        mark.setFixedSize(37, 37)
        glyph.addWidget(graphic("metric", "#1a1b22", 24), 0, Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(mark)
        brand = QVBoxLayout()
        brand.setSpacing(0)
        brand.addStretch()
        brand.addWidget(caption("Metric", "brand"))
        subtitle = caption("IMAGE MEASUREMENT", "brandSub")
        subtitle.setMinimumWidth(126)
        brand.addWidget(subtitle)
        brand.addStretch()
        layout.addLayout(brand)
        layout.addSpacing(9)
        separator = rule(True)
        separator.setFixedHeight(31)
        layout.addWidget(separator)
        layout.addSpacing(3)
        layout.addWidget(graphic("file", "#9aa9bd", 15))
        self.file_title = ElidedLabel("No image open", "filename")
        self.file_title.setMinimumWidth(76)
        self.file_title.setMaximumWidth(195)
        layout.addWidget(self.file_title, 1)
        self.sample_badge = caption("", "chip")
        self.sample_badge.setFixedHeight(21)
        self.sample_badge.setMinimumWidth(58)
        self.sample_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sample_badge.setToolTip("Synthetic example scene or session with unsaved edits")
        layout.addWidget(self.sample_badge)
        layout.addStretch(1)
        self.undo_button = button(glyph="undo", style="iconButton", tip="Undo (Ctrl+Z)")
        self.redo_button = button(glyph="redo", style="iconButton", tip="Redo (Ctrl+Shift+Z)")
        self.open_button = button("Open Image", "folder", tip="Open an image (Ctrl+O)")
        self.save_button = button("Save Session", "save", tip="Save session (Ctrl+S)")
        self.export_button = button(
            "Export   ▾",
            "export",
            style="primary",
            color="#201c20",
            tip="Export a CSV table or annotated PNG",
        )
        self.export_menu = QMenu(self.export_button)
        self.csv_action = self.export_menu.addAction("Measurements as CSV…")
        self.png_action = self.export_menu.addAction("Current view as annotated PNG…")
        self.export_button.setMenu(self.export_menu)
        for control in (
            self.undo_button,
            self.redo_button,
            self.open_button,
            self.save_button,
            self.export_button,
        ):
            control.ensurePolished()
            control.setMinimumWidth(control.sizeHint().width())
            layout.addWidget(control)
        return top

    def left_panel(self):
        panel, layout = frame("left", QVBoxLayout, (11, 19, 11, 13), 4)
        panel.setFixedWidth(172)
        layout.addWidget(caption("WORKSPACE", "section"))
        self.tool_buttons = {}
        for name, title, key, color in TOOLS[:2]:
            control = self.make_tool(name, title, key, color)
            layout.addWidget(control)
        layout.addSpacing(6)
        layout.addWidget(rule())
        layout.addSpacing(10)
        layout.addWidget(caption("CALIBRATION", "section"))
        self.calibrate_button = self.make_tool("calibration", "Calibrate", "C", REFERENCE)
        layout.addWidget(self.calibrate_button)
        layout.addSpacing(6)
        layout.addWidget(rule())
        layout.addSpacing(10)
        layout.addWidget(caption("MEASURE", "section"))
        for name, title, key, color in TOOLS[2:]:
            layout.addWidget(self.make_tool(name, title, key, color))
        layout.addStretch()
        self.open_session_button = button(
            "Open Session", "file", style="utility", tip="Open a Metric session (Ctrl+Shift+O)"
        )
        self.sample_button = button("Sample Project", "grid", style="utility")
        self.help_button = button("Keyboard Help", "help", style="utility", tip="Help and shortcuts (F1)")
        layout.addWidget(rule())
        layout.addSpacing(3)
        for control in (self.open_session_button, self.sample_button, self.help_button):
            layout.addWidget(control)
        return panel

    def make_tool(self, name, title, key, color):
        control = tool_row(name, title, key, color)
        control.clicked.connect(lambda: self.use_tool(name))
        self.tool_buttons[name] = control
        return control

    def workspace(self):
        stage, outer = frame("stage", QVBoxLayout)
        bar, layout = frame("stagebar", margins=(16, 0, 14, 0), spacing=8)
        bar.setFixedHeight(52)
        layout.addWidget(graphic("image", "#9fb0c4", 15))
        layout.addWidget(caption("Image workspace", "stageTitle"))
        layout.addStretch()
        tabs, tab_layout = frame("tabs", margins=(3, 3, 3, 3), spacing=3)
        tabs.setFixedHeight(36)
        self.original_button = button("Original", style="tab", height=28)
        self.rectified_button = button(
            "Rectified", "rectified", style="tab", height=28, tip="Perspective-corrected reference crop"
        )
        for control in (self.original_button, self.rectified_button):
            control.setCheckable(True)
            tab_layout.addWidget(control)
        layout.addWidget(tabs)
        outer.addWidget(bar)
        self.canvas = ImageCanvas()
        outer.addWidget(self.canvas, 1)
        controls, lower = frame("stagebar", margins=(13, 0, 13, 0), spacing=6)
        controls.setFixedHeight(42)
        self.view_dimensions = caption("No image", "muted")
        lower.addWidget(self.view_dimensions)
        lower.addStretch()
        self.zoom_out = button(glyph="minus", style="iconButton", height=28, tip="Zoom out")
        self.zoom_in = button(glyph="plus", style="iconButton", height=28, tip="Zoom in")
        self.zoom_value = caption("100%", "status")
        self.zoom_value.setFixedWidth(47)
        self.zoom_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.fit_button = button("Fit", "fit", style="fitButton", height=28, tip="Fit image (F)")
        for control in (self.zoom_out, self.zoom_value, self.zoom_in, self.fit_button):
            lower.addWidget(control)
        outer.addWidget(controls)
        return stage

    def inspector(self):
        panel, outer = frame("right", QVBoxLayout)
        panel.setFixedWidth(309)
        heading, title = frame("inspectorTitle", margins=(15, 0, 15, 0), spacing=7)
        heading.setFixedHeight(52)
        title.addWidget(caption("Inspector", "title"))
        title.addStretch()
        title.addWidget(caption("DISPLAY UNIT", "section"))
        self.unit = ComboBox()
        self.unit.setAccessibleName("Display and reference unit")
        self.unit.addItems(UNITS)
        self.unit.setFixedWidth(65)
        title.addWidget(self.unit)
        outer.addWidget(heading)
        outer.addWidget(rule())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        surface = QWidget()
        layout = QVBoxLayout(surface)
        layout.setContentsMargins(14, 15, 14, 13)
        layout.setSpacing(10)
        layout.addWidget(self.calibration_panel())
        layout.addSpacing(3)
        section, action_row = frame("measurementHeader", spacing=5)
        action_row.addWidget(caption("MEASUREMENTS", "section"))
        self.count = caption("0", "chip")
        self.count.setFixedHeight(19)
        tone(self.count, "muted")
        action_row.addWidget(self.count)
        action_row.addStretch()
        self.edit_button = button(
            glyph="edit", style="iconButton", height=28, tip="Edit selected measurement"
        )
        self.delete_button = button(
            glyph="trash", style="iconButton", height=28, tip="Delete selected measurement (Delete)"
        )
        action_row.addWidget(self.edit_button)
        action_row.addWidget(self.delete_button)
        layout.addWidget(section)
        self.card_area, self.card_layout = frame("cardArea", QVBoxLayout, spacing=6)
        layout.addWidget(self.card_area)
        self.empty_results = caption("Choose a measurement tool to add an annotation.", "muted", wrap=True)
        layout.addWidget(self.empty_results)
        layout.addStretch()
        note, note_layout = frame("planarNote", QVBoxLayout, (10, 9, 10, 10), 3)
        note_layout.addWidget(caption("Planar measurements", "subTitle"))
        note_layout.addWidget(
            caption(
                "Place the reference and the measured features on the same physical plane.",
                "muted",
                wrap=True,
            )
        )
        layout.addWidget(note)
        scroll.setWidget(surface)
        outer.addWidget(scroll, 1)
        return panel

    def calibration_panel(self):
        card, layout = frame("calcard", QVBoxLayout, (10, 10, 10, 10), 8)
        heading, row = frame("calHeader", spacing=6)
        row.addWidget(graphic("calibration", REFERENCE, 16))
        row.addWidget(caption("Calibration", "subTitle"))
        row.addStretch()
        self.calibration_badge = caption("No reference", "chip")
        row.addWidget(self.calibration_badge)
        layout.addWidget(heading)
        self.mode = ComboBox()
        self.mode.setAccessibleName("Calibration method")
        self.mode.addItem("Four-point planar", "planar")
        self.mode.addItem("Two-point scale", "scale")
        layout.addWidget(self.mode)
        dimensions, dimension_row = frame("dimensions", spacing=7)
        width, width_layout = frame("widthGroup", QVBoxLayout, spacing=4)
        self.width_label = caption("Width (mm)", "muted")
        self.width_input = QLineEdit()
        self.width_input.setAccessibleName("Reference width or length")
        self.width_input.setMaxLength(32)
        self.width_label.setBuddy(self.width_input)
        width_layout.addWidget(self.width_label)
        width_layout.addWidget(self.width_input)
        self.height_group, height_layout = frame("heightGroup", QVBoxLayout, spacing=4)
        self.height_label = caption("Height (mm)", "muted")
        self.height_input = QLineEdit()
        self.height_input.setAccessibleName("Reference height")
        self.height_input.setMaxLength(32)
        self.height_label.setBuddy(self.height_input)
        height_layout.addWidget(self.height_label)
        height_layout.addWidget(self.height_input)
        dimension_row.addWidget(width, 1)
        dimension_row.addWidget(self.height_group, 1)
        layout.addWidget(dimensions)
        self.calibration_info = caption("", "muted", wrap=True)
        self.calibration_info.setMinimumHeight(28)
        layout.addWidget(self.calibration_info)
        self.calibration_warning = caption("", "status", wrap=True)
        tone(self.calibration_warning, "warning")
        self.calibration_warning.hide()
        layout.addWidget(self.calibration_warning)
        actions, action_row = frame("calActions", spacing=7)
        self.calibration_action = button("Set Reference", "calibration", tip="Place calibration points")
        self.clear_draft_button = button("Reset", tip="Clear draft reference points")
        self.clear_draft_button.hide()
        action_row.addWidget(self.calibration_action, 1)
        action_row.addWidget(self.clear_draft_button)
        layout.addWidget(actions)
        return card

    def footer(self):
        bar, row = frame("statusbar", margins=(12, 0, 13, 0), spacing=7)
        bar.setFixedHeight(30)
        self.status_dot = QLabel()
        self.status_dot.setFixedSize(6, 6)
        row.addWidget(self.status_dot)
        self.status = caption("", "status")
        row.addWidget(self.status, 1)
        self.cursor_position = caption("X —    Y —", "status")
        self.cursor_position.setMinimumWidth(150)
        self.cursor_position.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.cursor_position)
        return bar

    def bind(self):
        self.open_button.clicked.connect(self.open_image_dialog)
        self.open_session_button.clicked.connect(self.open_session_dialog)
        self.save_button.clicked.connect(self.save)
        self.undo_button.clicked.connect(self.undo)
        self.redo_button.clicked.connect(self.redo)
        self.sample_button.clicked.connect(self.open_sample)
        self.help_button.clicked.connect(self.help)
        self.csv_action.triggered.connect(self.export_table)
        self.png_action.triggered.connect(self.export_image)
        self.original_button.clicked.connect(lambda: self.switch_view("original"))
        self.rectified_button.clicked.connect(lambda: self.switch_view("rectified"))
        self.zoom_out.clicked.connect(lambda: self.canvas.zoom_by(1 / 1.25))
        self.zoom_in.clicked.connect(lambda: self.canvas.zoom_by(1.25))
        self.fit_button.clicked.connect(self.canvas.fit)
        self.unit.currentTextChanged.connect(self.change_unit)
        self.mode.currentIndexChanged.connect(self.change_mode)
        self.calibration_action.clicked.connect(self.apply_or_start)
        self.width_input.returnPressed.connect(self.apply_from_field)
        self.height_input.returnPressed.connect(self.apply_from_field)
        self.clear_draft_button.clicked.connect(self.clear_draft)
        self.edit_button.clicked.connect(self.edit_annotation)
        self.delete_button.clicked.connect(self.delete_annotation)
        self.canvas.clicked.connect(self.add_point)
        self.canvas.finished.connect(self.finish)
        self.canvas.cancelled.connect(self.cancel)
        self.canvas.removed_point.connect(self.pop_point)
        self.canvas.selected.connect(self.select)
        self.canvas.vertex_moved.connect(self.move_vertex)
        self.canvas.pointer.connect(self.show_pointer)
        self.canvas.zoom_changed.connect(lambda zoom: self.zoom_value.setText(f"{zoom:.0%}"))
        self.canvas.open_requested.connect(self.open_image_dialog)
        for sequence, action in (
            ("Ctrl+O", self.open_image_dialog),
            ("Ctrl+Shift+O", self.open_session_dialog),
            ("Ctrl+S", self.save),
            ("Ctrl+Shift+S", lambda: self.save(as_new=True)),
            ("Ctrl+Z", self.undo),
            ("Ctrl+Shift+Z", self.redo),
            ("Ctrl+Y", self.redo),
            ("Delete", self.delete_annotation),
            ("F1", self.help),
        ):
            self.shortcut(sequence, action)
        for name, _, key, _ in (*TOOLS, ("calibration", "Calibrate", "C", REFERENCE)):
            self.shortcut(key, lambda mode=name: self.use_tool(mode), canvas=True)
        self.shortcut("F", self.canvas.fit, canvas=True)

    def shortcut(self, sequence, action, *, canvas=False):
        shortcut = QShortcut(QKeySequence(sequence), self.canvas if canvas else self)
        if canvas:
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
        shortcut.activated.connect(action)
        self.shortcuts.append(shortcut)

    def replace_workspace(self, photo, state=None, *, sample=False, path=None, relinked=False):
        self.photo, self.sample, self.session_path = photo, sample, path
        self.history.reset(state)
        self.saved_state = None if relinked else self.state
        self.selection = None
        self.tool = "select"
        self.message = ""
        self.draft.clear()
        self.canvas.set_photo(photo)
        self.canvas.set_tool("select")
        self.sync_calibration()
        self.refresh()
        self.canvas.setFocus()

    def abandon_changes(self):
        if self.saved_state is self.state:
            return True
        options = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self,
            "Unsaved session",
            "Save changes to this measurement session?",
            options.Save | options.Discard | options.Cancel,
            options.Save,
        )
        if answer == options.Cancel:
            return False
        return answer == options.Discard or self.save()

    def open_sample(self):
        if self.abandon_changes():
            try:
                self.replace_workspace(*sample_project(), sample=True)
            except (ImageError, GeometryError) as exc:
                self.error(str(exc))
                self.refresh()

    def open_image_dialog(self):
        name, _ = QFileDialog.getOpenFileName(self, "Open source image", self.last_folder, IMAGE_FILTER)
        if name:
            self.open_image(name)

    def open_image(self, name):
        if not self.abandon_changes():
            return
        started = perf_counter()
        photo = self.run_busy(lambda: load_photo(name))
        if photo is not None:
            self.last_folder = str(photo.path.parent)
            self.replace_workspace(photo)
            self.notify(
                f"Image loaded in {perf_counter() - started:.2f} s. Set a reference to begin measuring."
            )

    def open_session_dialog(self):
        name, _ = QFileDialog.getOpenFileName(self, "Open Metric session", self.last_folder, SESSION_FILTER)
        if name:
            self.open_session(name)

    def open_session(self, name):
        if not self.abandon_changes():
            return
        path = Path(name).resolve()
        replacement = None
        while True:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                photo, state = read_session(path, replacement)
            except RelinkRequired as exc:
                missing = str(exc)
            except SessionError as exc:
                missing = None
                error = str(exc)
            else:
                break
            finally:
                QApplication.restoreOverrideCursor()
            if missing is None:
                self.error(error)
                return
            replacement, _ = QFileDialog.getOpenFileName(
                self, f"Locate original image — {missing}", str(path.parent), IMAGE_FILTER
            )
            if not replacement:
                return
        self.last_folder = str(path.parent)
        self.replace_workspace(photo, state, path=path, relinked=replacement is not None)
        self.notify(
            "Session reopened." if replacement is None else "Source image relinked. Save to store its path."
        )

    def save(self, *, as_new=False):
        if not self.photo:
            return False
        path = self.session_path
        if path is None or as_new:
            suggestion = path or (Path(self.last_folder) / f"{self.photo.path.stem}.metric.json")
            name, _ = QFileDialog.getSaveFileName(
                self, "Save measurement session", str(suggestion), SESSION_FILTER
            )
            if not name:
                return False
            path = Path(name if name.lower().endswith(".json") else f"{name}.metric.json").resolve()
        if path == self.photo.path:
            self.error("Choose a different file for the session.")
            return False
        if self.run_busy(lambda: save_session(path, self.photo, self.state)):
            self.session_path = path
            self.last_folder = str(path.parent)
            self.saved_state = self.state
            self.notify(f"Session saved · {path.name}", "success")
            self.refresh()
            return True
        return False

    def export_table(self):
        self.export("CSV measurements", "csv", lambda path: export_csv(path, self.state))

    def export_image(self):
        rectified = self.canvas.view == "rectified"
        self.export(
            "Annotated PNG",
            "png",
            lambda path: export_png(path, self.photo, self.state, rectified=rectified),
        )

    def export(self, title, extension, writer):
        if not self.photo:
            return
        suggestion = Path(self.last_folder) / f"{self.photo.path.stem}-measurements.{extension}"
        name, _ = QFileDialog.getSaveFileName(
            self, f"Export {title}", str(suggestion), f"{extension.upper()} (*.{extension})"
        )
        if not name:
            return
        path = Path(name if name.lower().endswith(f".{extension}") else f"{name}.{extension}").resolve()
        if path == self.photo.path or path == self.session_path:
            self.error("Choose a different file for the export.")
            return
        if self.run_busy(lambda: writer(path)):
            self.last_folder = str(path.parent)
            self.notify(f"Exported · {path.name}", "success")

    def run_busy(self, operation):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            result = operation()
            return True if result is None else result
        except (OSError, ValueError, MemoryError) as exc:
            message = str(exc) or "The operation exceeded available memory."
        finally:
            QApplication.restoreOverrideCursor()
        self.error(message)
        return None

    def error(self, message):
        self.notify(message, "warning")
        box = QMessageBox(QMessageBox.Icon.Warning, "Metric", message, QMessageBox.StandardButton.Ok, self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.exec()

    def notify(self, message, value=""):
        self.message, self.message_tone = message, value
        self.refresh_status()

    def use_tool(self, name):
        if self.photo is None or (name in KINDS and self.state.calibration is None):
            return
        if name == self.tool:
            self.refresh()
            self.canvas.setFocus()
            return
        previous = self.tool
        self.tool = name
        self.draft.clear()
        self.message = ""
        if name == "calibration":
            self.switch_view("original")
        elif previous == "calibration":
            self.sync_calibration()
        self.canvas.set_tool(name)
        self.refresh()
        self.canvas.setFocus()

    def switch_view(self, view):
        if view == "rectified" and (
            self.state.calibration is None
            or self.state.calibration.mode != "planar"
            or self.tool == "calibration"
        ):
            self.refresh_view()
            return
        if view != self.canvas.view:
            self.run_busy(lambda: self.canvas.set_view(view))
        self.refresh_view()

    def change_mode(self):
        mode = self.mode.currentData()
        if mode == self.calibration_mode:
            return
        self.calibration_mode = mode
        self.draft.clear()
        self.canvas.set_draft(())
        if self.photo and self.tool != "calibration":
            self.use_tool("calibration")
        else:
            self.refresh()

    def change_unit(self, unit):
        if not self.photo or unit == self.state.unit:
            return
        previous = self.state.unit
        if self.tool == "calibration":
            for field in (self.width_input, self.height_input):
                try:
                    value = float(field.text()) * UNITS[previous] / UNITS[unit]
                except ValueError:
                    continue
                field.setText(format(value, ".15g"))
        self.history.commit(unit=unit)
        if self.tool != "calibration":
            self.sync_calibration()
        self.refresh()

    def sync_calibration(self):
        calibration = self.state.calibration
        unit = self.state.unit
        with QSignalBlocker(self.unit), QSignalBlocker(self.mode):
            self.unit.setCurrentText(unit)
            self.calibration_mode = calibration.mode if calibration else "planar"
            self.mode.setCurrentIndex(self.mode.findData(self.calibration_mode))
        width = calibration.width_mm if calibration else 100.0
        height = calibration.height_mm if calibration and calibration.height_mm else 60.0
        self.width_input.setText(format(width / UNITS[unit], ".15g"))
        self.height_input.setText(format(height / UNITS[unit], ".15g"))

    def required_reference(self):
        return 2 if self.calibration_mode == "scale" else 4

    def apply_from_field(self):
        if self.tool == "calibration" and len(self.draft) == self.required_reference():
            self.apply_or_start()

    def apply_or_start(self):
        if self.tool != "calibration":
            self.use_tool("calibration")
            return
        try:
            calibration = calibrate(
                self.calibration_mode,
                self.draft,
                self.width_input.text(),
                self.height_input.text(),
                self.state.unit,
            )
        except GeometryError as exc:
            self.notify(str(exc), "warning")
            return
        self.history.commit(calibration=calibration)
        self.use_tool("select")
        self.notify(
            "Calibration applied." if not calibration.warning else calibration.warning,
            "success" if not calibration.warning else "warning",
        )

    def add_point(self, point):
        maximum = self.required_reference() if self.tool == "calibration" else KINDS[self.tool][1]
        if len(self.draft) >= maximum:
            return
        if self.tool in ("polyline", "polygon") and self.draft:
            x, y = self.draft[-1]
            if hypot(point[0] - x, point[1] - y) < 0.25:
                return
        self.message = ""
        self.draft.append(point)
        self.canvas.set_draft(self.draft)
        if self.tool in ("line", "angle") and len(self.draft) == maximum:
            self.finish()
        else:
            self.refresh()

    def pop_point(self):
        if self.draft:
            self.draft.pop()
            self.message = ""
            self.canvas.set_draft(self.draft)
            self.refresh()

    def clear_draft(self):
        self.draft.clear()
        self.message = ""
        self.canvas.set_draft(())
        self.refresh()
        self.canvas.setFocus()

    def cancel(self):
        if self.tool != "select":
            self.use_tool("select")
        elif self.selection:
            self.select(None)

    def finish(self):
        if self.tool == "calibration" and len(self.draft) == self.required_reference():
            self.apply_or_start()
        if self.tool not in KINDS:
            return
        try:
            result = measure(self.state.calibration, self.tool, self.draft)
        except GeometryError as exc:
            self.notify(str(exc), "warning")
            return
        if len(self.state.annotations) >= MAX_ANNOTATIONS:
            self.notify(f"Each session supports up to {MAX_ANNOTATIONS} measurements.", "warning")
            return
        existing = {item.name for item in self.state.annotations}
        title = KIND_NAMES[self.tool]
        index = 1
        while f"{title} {index}" in existing:
            index += 1
        annotation = Annotation.create(self.tool, f"{title} {index}", self.draft)
        self.history.commit(annotations=(*self.state.annotations, annotation))
        self.draft.clear()
        self.canvas.set_draft(())
        self.select(annotation.id)
        if result.outside:
            self.notify("Measurement extends outside the calibrated rectangle.", "warning")

    def select(self, identifier):
        self.selection = identifier
        self.message = ""
        self.refresh()

    def select_card(self, identifier):
        self.use_tool("select")
        self.select(identifier)
        self.cards[identifier].setFocus()

    def commit_annotation(self, annotation, name, points):
        if not 1 <= len(name) <= 80 or not name.isprintable():
            raise SessionError("Enter a printable name of up to 80 characters.")
        checked = check_points(points, (self.photo.width, self.photo.height), KINDS[annotation.kind])
        result = measure(self.state.calibration, annotation.kind, checked)
        updated = replace(annotation, name=name, points=checked)
        if updated != annotation:
            self.history.commit(
                annotations=tuple(
                    updated if item.id == annotation.id else item for item in self.state.annotations
                )
            )
        self.refresh()
        if result.outside:
            self.notify("Measurement extends outside the calibrated rectangle.", "warning")

    def move_vertex(self, identifier, index, point):
        annotation = self.annotation
        if annotation is None or annotation.id != identifier:
            return
        points = list(annotation.points)
        points[index] = point
        try:
            self.commit_annotation(annotation, annotation.name, points)
        except (GeometryError, SessionError) as exc:
            self.notify(str(exc), "warning")

    def edit_annotation(self):
        annotation = self.annotation
        if annotation is None:
            return
        dialog = EditAnnotation(annotation, self)

        def save_edit():
            try:
                points = dialog.coordinates()
            except ValueError:
                dialog.show_error("Enter numeric coordinates for every vertex.")
                return
            try:
                self.commit_annotation(annotation, dialog.name.text().strip(), points)
            except (GeometryError, SessionError) as exc:
                dialog.show_error(str(exc))
            else:
                dialog.accept()

        dialog.buttons.accepted.connect(save_edit)
        dialog.exec()

    def delete_annotation(self):
        if self.selection is None or isinstance(QApplication.focusWidget(), QLineEdit):
            return
        self.history.commit(
            annotations=tuple(item for item in self.state.annotations if item.id != self.selection)
        )
        self.select(None)

    def step_history(self, direction):
        if self.draft and direction == "undo":
            self.pop_point()
            return
        getattr(self.history, direction)()
        if self.annotation is None:
            self.selection = None
        self.draft.clear()
        self.message = ""
        self.tool = "select"
        self.canvas.set_tool(self.tool)
        self.sync_calibration()
        self.refresh()
        self.canvas.setFocus()

    def undo(self):
        self.step_history("undo")

    def redo(self):
        self.step_history("redo")

    def refresh(self):
        image = self.photo is not None
        calibration = self.state.calibration
        self.canvas.set_state(self.state, self.selection)
        for name, control in self.tool_buttons.items():
            control.setEnabled(image and (name not in KINDS or calibration is not None))
            control.setChecked(self.tool == name)
        self.undo_button.setEnabled(bool(self.history.past or self.draft))
        self.redo_button.setEnabled(bool(self.history.future))
        self.save_button.setEnabled(image)
        self.export_button.setEnabled(image)
        self.csv_action.setEnabled(bool(self.state.annotations))
        self.edit_button.setEnabled(self.annotation is not None)
        self.delete_button.setEnabled(self.annotation is not None)
        title = self.photo.path.name if image else "No image open"
        self.file_title.set_value(title)
        self.file_title.setToolTip(str(self.photo.path) if image else title)
        dirty = self.saved_state is not self.state
        self.sample_badge.setVisible(self.sample or dirty)
        self.sample_badge.setText("UNSAVED" if dirty else "SAMPLE")
        tone(self.sample_badge, "active" if dirty else "muted")
        self.refresh_calibration()
        self.refresh_measurements()
        self.refresh_view()
        self.refresh_status()

    def refresh_calibration(self):
        calibration = self.state.calibration
        editing = self.tool == "calibration"
        planar = self.calibration_mode == "planar"
        unit = self.state.unit
        self.mode.setEnabled(self.photo is not None)
        self.unit.setEnabled(self.photo is not None)
        for control in (self.width_input, self.height_input):
            control.setReadOnly(not editing)
            control.setEnabled(self.photo is not None)
        self.height_group.setVisible(planar)
        self.width_label.setText(f"{'Width' if planar else 'Length'} ({unit})")
        self.height_label.setText(f"Height ({unit})")
        self.clear_draft_button.setVisible(editing)
        self.clear_draft_button.setEnabled(bool(self.draft))
        self.calibration_action.setEnabled(
            self.photo is not None and (not editing or len(self.draft) == self.required_reference())
        )
        self.calibration_action.setText(
            "Apply Calibration" if editing else "Recalibrate" if calibration else "Set Reference"
        )
        if editing:
            self.calibration_badge.setText(f"{len(self.draft)} / {self.required_reference()} points")
            tone(self.calibration_badge, "active")
            info = (
                "Click upper-left, upper-right, lower-right, then lower-left."
                if planar
                else "Click both ends of a known length."
            )
        elif calibration:
            self.calibration_badge.setText("Calibrated" if not calibration.warning else "Review")
            tone(self.calibration_badge, "success" if not calibration.warning else "active")
            info = (
                "Four reference points enable perspective correction."
                if planar
                else "Uniform scale for approximately front-facing images."
            )
        else:
            self.calibration_badge.setText("No reference")
            tone(self.calibration_badge, "muted")
            info = (
                "Import an image to set a reference."
                if not self.photo
                else "Set a reference before measuring."
            )
        self.calibration_info.setText(info)
        warning = calibration.warning if calibration else ""
        self.calibration_warning.setVisible(bool(warning) and not editing)
        self.calibration_warning.setText(warning)

    def refresh_measurements(self):
        if self.cards_state is not self.state:
            while self.card_layout.count():
                item = self.card_layout.takeAt(0)
                item.widget().hide()
                item.widget().deleteLater()
            self.cards = {}
            self.result_counts = Counter()
            for annotation in self.state.annotations:
                try:
                    result = measure(self.state.calibration, annotation.kind, annotation.points)
                except GeometryError as exc:
                    value, detail, color = "Invalid", "Review geometry", INVALID
                    tooltip = str(exc)
                    self.result_counts["invalid"] += 1
                else:
                    value = result_label(result, annotation.kind, self.state.unit)
                    color = COLORS[annotation.kind]
                    detail = KIND_NAMES[annotation.kind]
                    if result.perimeter is not None:
                        detail = f"{format_value(result.perimeter, self.state.unit)} perimeter"
                    tooltip = "Outside calibrated reference" if result.outside else detail
                    if result.outside:
                        detail = "Outside reference"
                        if result.perimeter is not None:
                            tooltip += f" · {format_value(result.perimeter, self.state.unit)} perimeter"
                        self.result_counts["outside"] += 1
                card = MeasurementCard(annotation, color, value, detail)
                card.setToolTip(f"{annotation.name} · {value}\n{tooltip}")
                card.clicked.connect(lambda _, identifier=annotation.id: self.select_card(identifier))
                self.card_layout.addWidget(card)
                self.cards[annotation.id] = card
            self.cards_state = self.state
            self.count.setText(str(len(self.state.annotations)))
            self.empty_results.setVisible(not self.cards)
        for identifier, card in self.cards.items():
            card.setChecked(identifier == self.selection)

    def refresh_view(self):
        image = self.canvas.image
        calibration = self.state.calibration
        self.original_button.setChecked(self.canvas.view == "original")
        self.rectified_button.setChecked(self.canvas.view == "rectified")
        self.original_button.setEnabled(image is not None)
        self.rectified_button.setEnabled(
            bool(calibration and calibration.mode == "planar" and self.tool != "calibration")
        )
        for control in (self.zoom_out, self.zoom_in, self.fit_button, self.zoom_value):
            control.setEnabled(image is not None)
        if image is None:
            dimensions = "No image"
            self.zoom_value.setText("—")
        elif self.canvas.view == "rectified":
            dimensions = f"{image.width():,} × {image.height():,} px  ·  Reference crop"
        else:
            dimensions = f"{self.photo.width:,} × {self.photo.height:,} px"
        self.view_dimensions.setText(dimensions)

    def refresh_status(self):
        value = self.message_tone if self.message else ""
        if self.message:
            text = self.message
        elif not self.photo:
            text = "Open or drop a source image or a Metric session."
        elif self.tool == "calibration":
            count, maximum = len(self.draft), self.required_reference()
            text = (
                f"Place reference point {count + 1} of {maximum}."
                if count < maximum
                else "Enter the reference dimensions and apply calibration."
            )
        elif self.tool == "hand":
            text = "Drag to pan · Scroll to zoom"
        elif self.tool in KINDS:
            instructions = {
                "line": "Click the two endpoints.",
                "polyline": "Click each vertex. Press Enter or double-click to finish.",
                "angle": "Click the first arm, the angle vertex, then the second arm.",
                "polygon": "Click vertices around the boundary. Press Enter or double-click to close.",
            }
            text = instructions[self.tool]
        elif self.state.calibration is None:
            text = "Set a reference to enable calibrated measurements."
        elif self.result_counts["invalid"] or self.result_counts["outside"]:
            text = (
                f"{self.result_counts['outside']} outside the reference  ·  "
                f"{self.result_counts['invalid']} invalid"
            )
            value = "warning"
        elif self.state.calibration.warning:
            text, value = self.state.calibration.warning, "warning"
        else:
            text = "Calibrated  ·  Drag a measurement point to edit  ·  Scroll to zoom"
            value = "success"
        self.status.setText(text)
        self.status.setToolTip(text)
        tone(self.status, value)
        color = {"success": "#69d5ae", "warning": "#ff9c65"}.get(value, "#8da2bd")
        self.status_dot.setStyleSheet(f"background: {color}; border-radius: 3px;")

    def show_pointer(self, point):
        text = f"X {point[0]:,.1f}    Y {point[1]:,.1f} px" if point is not None else "X —    Y —"
        self.cursor_position.setText(text)

    def help(self):
        text = (
            "Open or drop a PNG, JPEG, BMP, TIFF, or a .metric.json session. For four-point calibration, "
            "click clockwise from the upper-left reference corner, enter the physical dimensions, and apply. "
            "Use two-point scale for approximately front-facing images.\n\n"
            "With the canvas focused, press V to select, H to pan, C to calibrate, L for line, P for polyline, "
            "A for angle, G for polygon, or F to fit. Scroll to zoom. Drag with Space held or use the middle mouse button "
            "to pan. Enter or double-click finishes a polyline or polygon. Backspace or right-click "
            "removes the last draft point. Escape cancels the draft.\n\n"
            "Select an annotation to drag its vertices or edit its name or coordinates in the Inspector. "
            "Use Delete to remove it. Ctrl+Z and Ctrl+Shift+Z undo and redo. Ctrl+S saves a session. "
            "Keep the original image with the session file.\n\n"
            "Keep the reference and the measured features in the same physical plane. Lens distortion, "
            "placement error, and perspective outside the reference can reduce accuracy. "
            "The Rectified view shows the reference crop."
        )
        box = QMessageBox(
            QMessageBox.Icon.Information,
            "Metric help & shortcuts",
            text,
            QMessageBox.StandardButton.Ok,
            self,
        )
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.exec()

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            filename = urls[0].toLocalFile()
            if filename.lower().endswith(".json"):
                self.open_session(filename)
            else:
                self.open_image(filename)
            event.acceptProposedAction()

    def closeEvent(self, event):
        if self.abandon_changes():
            event.accept()
        else:
            event.ignore()
