import csv

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QFileDialog

from metric.geometry import measure, project
from metric.session import read_session
from metric.synthetic import PHOTO_REFERENCE, synthetic_points
from metric.window import MainWindow

LEFT = Qt.MouseButton.LeftButton
MIDDLE = Qt.MouseButton.MiddleButton


def click_image(window, original):
    point = project(window.canvas.original_to_screen(), [original])[0]
    QTest.mouseClick(window.canvas, LEFT, pos=QPoint(round(point[0]), round(point[1])))


def test_viewport_measurement_invariance_under_pan_zoom_resize_and_rectification(app):
    window = MainWindow()
    window.show()
    app.processEvents()
    feature = synthetic_points([(45, 28), (57, 34)])
    calibration = window.state.calibration
    expected = measure(calibration, "line", feature).value
    for view in ("original", "rectified"):
        window.switch_view(view)
        for width, height in ((1392, 872), (980, 685), (1280, 740)):
            window.resize(width, height)
            app.processEvents()
            canvas = window.canvas
            canvas.zoom_by(1.35)
            canvas.viewport.pan(12, -9)
            screen = project(canvas.original_to_screen(), feature)
            regenerated = [canvas.screen_to_original(QPointF(*point)) for point in screen]
            np.testing.assert_allclose(regenerated, feature, atol=1e-10)
            assert measure(calibration, "line", regenerated).value == pytest.approx(expected, abs=1e-10)
            canvas.fit()
    window.close()


def test_full_gui_workflow_with_drag_drop_and_saved_exports(tmp_path, app, monkeypatch):
    photo_path = tmp_path / "reference.png"
    Image.new("RGB", (1440, 1000), "#314053").save(photo_path)
    window = MainWindow(sample=False)
    window.show()
    app.processEvents()
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(photo_path))])
    entering = QDragEnterEvent(
        QPoint(440, 250), Qt.DropAction.CopyAction, mime, LEFT, Qt.KeyboardModifier.NoModifier
    )
    window.dragEnterEvent(entering)
    assert entering.isAccepted()
    event = QDropEvent(
        QPointF(440, 250), Qt.DropAction.CopyAction, mime, LEFT, Qt.KeyboardModifier.NoModifier
    )
    window.dropEvent(event)
    assert event.isAccepted() and window.photo.path == photo_path
    assert not window.tool_buttons["line"].isEnabled()
    QTest.mouseClick(window.calibrate_button, LEFT)
    assert not window.calibration_action.isEnabled()
    for point in PHOTO_REFERENCE:
        click_image(window, point)
    assert window.calibration_action.isEnabled()
    QTest.mouseClick(window.calibration_action, LEFT)
    assert window.state.calibration.mode == "planar"
    assert window.rectified_button.isEnabled()
    QTest.mouseClick(window.rectified_button, LEFT)
    assert window.canvas.view == "rectified"
    QTest.mouseClick(window.tool_buttons["line"], LEFT)
    for point in synthetic_points([(18, 30), (48, 30)]):
        click_image(window, point)
    line = window.state.annotations[0]
    assert measure(window.state.calibration, "line", line.points).value == pytest.approx(30, abs=0.4)
    QTest.mouseClick(window.tool_buttons["polygon"], LEFT)
    for point in synthetic_points([(55, 20), (75, 20), (75, 40), (55, 40)]):
        click_image(window, point)
    QTest.keyClick(window.canvas, Qt.Key.Key_Return)
    polygon = window.state.annotations[-1]
    assert polygon.kind == "polygon"
    assert measure(window.state.calibration, "polygon", polygon.points).value == pytest.approx(400, abs=5)
    QTest.mouseClick(window.cards[line.id], LEFT)
    old = window.state.annotations[0].points
    first = project(window.canvas.original_to_screen(), [old[0]])[0]
    canvas_position = QPoint(round(first[0]), round(first[1]))
    QTest.mousePress(window.canvas, LEFT, pos=canvas_position)
    QTest.mouseMove(window.canvas, canvas_position + QPoint(22, 6), delay=2)
    QTest.mouseRelease(window.canvas, LEFT, pos=canvas_position + QPoint(22, 6))
    assert window.state.annotations[0].points != old
    QTest.mouseClick(window.undo_button, LEFT)
    assert window.state.annotations[0].points == old
    QTest.mouseClick(window.redo_button, LEFT)
    assert window.state.annotations[0].points != old
    start = QPoint(300, 240)
    before = window.canvas.viewport.offset_x
    QTest.mousePress(window.canvas, MIDDLE, pos=start)
    QTest.mouseMove(window.canvas, start + QPoint(20, 0), delay=2)
    QTest.mouseRelease(window.canvas, MIDDLE, pos=start + QPoint(20, 0))
    assert window.canvas.viewport.offset_x == pytest.approx(before + 20)
    window.unit.setCurrentText("in")
    session_path, csv_path, png_path = (
        tmp_path / f"results.{suffix}" for suffix in ("metric.json", "csv", "png")
    )
    outputs = iter((session_path, csv_path, png_path))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(next(outputs)), ""))
    QTest.mouseClick(window.save_button, LEFT)
    window.csv_action.trigger()
    window.png_action.trigger()
    assert read_session(session_path)[1].unit == "in"
    assert read_session(session_path)[1].annotations == window.state.annotations
    with csv_path.open(encoding="utf-8-sig") as exported:
        assert [row["unit"] for row in csv.DictReader(exported)] == ["in", "in^2"]
    with Image.open(png_path) as exported:
        assert exported.width / exported.height == pytest.approx(100 / 60, rel=0.02)
    window.open_session(session_path)
    assert window.state.unit == "in" and len(window.state.annotations) == 2
    relocated = photo_path.rename(tmp_path / "relocated.png")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(relocated), ""))
    window.open_session(session_path)
    assert window.photo.path == relocated
    assert window.saved_state is not window.state
    assert window.save()
    assert read_session(session_path)[0].path == relocated
    QTest.mouseClick(window.cards[line.id], LEFT)
    QTest.mouseClick(window.delete_button, LEFT)
    assert len(window.state.annotations) == 1
    QTest.mouseClick(window.undo_button, LEFT)
    assert len(window.state.annotations) == 2
    window.close()


def test_two_point_calibration_and_angle_without_rectified_view(app):
    window = MainWindow()
    window.show()
    app.processEvents()
    window.mode.setCurrentIndex(window.mode.findData("scale"))
    window.width_input.setText("100")
    click_image(window, (200, 300))
    click_image(window, (700, 300))
    QTest.mouseClick(window.calibration_action, LEFT)
    assert window.state.calibration.mode == "scale"
    assert not window.rectified_button.isEnabled()
    QTest.mouseClick(window.tool_buttons["angle"], LEFT)
    for point in ((400, 380), (400, 560), (600, 560)):
        click_image(window, point)
    assert measure(
        window.state.calibration, "angle", window.state.annotations[-1].points
    ).value == pytest.approx(90)
    window.replace_workspace(window.photo)
    window.close()


def test_polyline_double_click_and_edit_dialog(app):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QDialogButtonBox

    window = MainWindow()
    window.show()
    app.processEvents()
    QTest.mouseClick(window.tool_buttons["polyline"], LEFT)
    vertices = synthetic_points([(20, 33), (28, 33), (28, 46)])
    for vertex in vertices:
        click_image(window, vertex)
    last = project(window.canvas.original_to_screen(), [vertices[-1]])[0]
    QTest.mouseDClick(window.canvas, LEFT, pos=QPoint(round(last[0]), round(last[1])))
    identifier = window.annotation.id
    assert window.annotation.kind == "polyline"
    assert measure(window.state.calibration, "polyline", window.annotation.points).value == pytest.approx(
        21, abs=0.5
    )
    QTest.mouseClick(window.cards[identifier], LEFT)

    def revise():
        dialog = app.activeModalWidget()
        dialog.name.setText("Routing length")
        dialog.table.item(0, 0).setText(str(vertices[0][0]))
        dialog.buttons.button(QDialogButtonBox.StandardButton.Save).click()

    QTimer.singleShot(0, revise)
    QTest.mouseClick(window.edit_button, LEFT)
    assert window.annotation.name == "Routing length"
    assert window.annotation.points[0][0] == vertices[0][0]
    window.replace_workspace(window.photo)
    window.close()
