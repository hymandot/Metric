import csv
import json
from dataclasses import replace
from shutil import copyfile

import numpy as np
import pytest
from PIL import Image

from metric.exporting import export_csv
from metric.png_export import export_png
from metric.sample import sample_project
from metric.session import Annotation, History, RelinkRequired, SessionError, read_session, save_session
from metric.synthetic import SAMPLE_IMAGE, synthetic_points


def test_session_roundtrip_relink_and_image_integrity(tmp_path):
    photo, state = sample_project()
    photo_path = tmp_path / "source.jpg"
    copyfile(SAMPLE_IMAGE, photo_path)
    session_path = tmp_path / "notes.metric.json"
    save_session(session_path, replace(photo, path=photo_path), state)
    document = json.loads(session_path.read_text(encoding="utf-8"))
    assert document["version"] == 1
    assert document["image"]["path"] == "source.jpg"
    loaded_photo, loaded_state = read_session(session_path)
    assert loaded_photo.path == photo_path
    assert loaded_state.annotations == state.annotations
    assert loaded_state.unit == state.unit
    np.testing.assert_array_equal(loaded_state.calibration.matrix, state.calibration.matrix)
    moved = photo_path.rename(tmp_path / "moved.jpg")
    with pytest.raises(RelinkRequired):
        read_session(session_path)
    assert read_session(session_path, moved)[0].path == moved
    Image.new("RGB", (loaded_photo.width, loaded_photo.height)).save(photo_path)
    with pytest.raises(RelinkRequired, match="differs"):
        read_session(session_path)


@pytest.mark.parametrize(
    "changes",
    [
        {"version": True},
        {"version": 2},
        {"unit": "feet"},
        {"image": "invalid"},
        {"annotations": ["bad"]},
        {"annotations": [{"id": "bad"}]},
        {"calibration": {"mode": "scale", "points": [[0, 0], [1, 0]], "width_mm": 80, "height_mm": None}},
        {"calibration": None},
    ],
)
def test_malformed_sessions_are_rejected(tmp_path, changes):
    photo, state = sample_project()
    path = tmp_path / "test.metric.json"
    save_session(path, photo, state)
    document = json.loads(path.read_text(encoding="utf-8"))
    document.update(changes)
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(SessionError):
        read_session(path)


def test_history_includes_annotations_units_and_branching():
    _, original = sample_project()
    history = History(original)
    history.commit(unit="cm")
    history.commit(annotations=original.annotations[:-1])
    history.undo()
    assert history.state.unit == "cm"
    assert history.state.annotations == original.annotations
    history.undo()
    assert history.state is original
    history.redo()
    assert history.state.unit == "cm"
    history.commit(unit="in")
    assert not history.future


def test_csv_exports_units_precision_and_warnings(tmp_path):
    _, state = sample_project()
    extra = Annotation.create("line", "= SUM(1,2)", synthetic_points([(-2, 4), (8, 4)]))
    invalid = Annotation.create("line", "Duplicate", [(299, 208), (299, 208)])
    state = replace(state, unit="cm", annotations=(*state.annotations, extra, invalid))
    path = tmp_path / "results.csv"
    export_csv(path, state)
    with path.open(newline="", encoding="utf-8-sig") as file:
        polygon, length, angle, exterior, broken = csv.DictReader(file)
    assert float(polygon["value"]) == pytest.approx(6)
    assert polygon["unit"] == "cm^2"
    assert float(polygon["perimeter"]) == pytest.approx(10)
    assert polygon["perimeter_unit"] == "cm"
    assert float(length["value"]) == pytest.approx(4.66)
    assert angle["unit"] == "deg"
    assert float(angle["value"]) == pytest.approx(90)
    assert exterior["name"] == "'= SUM(1,2)"
    assert exterior["status"] == "outside_reference"
    assert broken["value"] == "" and broken["status"].startswith("invalid:")


def test_png_contains_annotations_and_rectified_reference(tmp_path, app):
    photo, state = sample_project()
    original_path, rectified_path = tmp_path / "original.png", tmp_path / "corrected.png"
    export_png(original_path, photo, state)
    export_png(rectified_path, photo, state, rectified=True)
    with Image.open(original_path) as exported:
        assert exported.format == "PNG"
        assert exported.size == (photo.width, photo.height)
        assert "planar" in exported.info["Description"]
        pixels = np.asarray(exported)
        changed = np.any(pixels != photo.rgb, axis=-1)
        assert 1_000 < np.count_nonzero(changed) < 120_000
    with Image.open(rectified_path) as corrected:
        assert corrected.width / corrected.height == pytest.approx(100 / 60, rel=0.01)
        assert corrected.size != (photo.width, photo.height)


@pytest.mark.parametrize(
    "filename, mode",
    [
        ("calibration-bench.metric.json", "planar"),
        ("front-facing-bench.metric.json", "scale"),
    ],
)
def test_bundled_examples_include_reopenable_sessions(filename, mode):
    photo, state = read_session(SAMPLE_IMAGE.with_name(filename))
    assert photo.width > 1000 and photo.height > 600
    assert state.calibration.mode == mode
    assert len(state.annotations) >= 2
