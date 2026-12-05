import numpy as np
import pytest

from metric.geometry import GeometryError, calibrate, measure, project
from metric.synthetic import INTERIOR_MM, PHOTO_REFERENCE, REFERENCE_MM, synthetic_points


def test_known_euclidean_results_and_units():
    calibration = calibrate("scale", [(10, 10), (110, 10)], 1, unit="in")
    assert measure(calibration, "line", [(10, 10), (110, 10)]).value == pytest.approx(25.4)
    assert measure(calibration, "polyline", [(0, 0), (50, 0), (50, 50)]).value == pytest.approx(25.4)
    assert measure(calibration, "angle", [(0, 0), (50, 0), (100, 50)]).value == pytest.approx(135)
    polygon = measure(calibration, "polygon", [(0, 0), (100, 0), (100, 100), (0, 100)])
    assert polygon.value == pytest.approx(25.4**2)
    assert polygon.perimeter == pytest.approx(101.6)


def test_rotated_scale_reference():
    result = calibrate("scale", [(10, 20), (10, 120)], 20, unit="cm")
    np.testing.assert_allclose(
        result.transform([(10, 20), (10, 120), (20, 20)]), [[0, 0], [200, 0], [0, -20]], atol=1e-12
    )


def test_required_100_by_60_regression():
    calibration = calibrate("planar", PHOTO_REFERENCE, 100, 60)
    interior = synthetic_points(INTERIOR_MM)
    assert measure(calibration, "line", interior[:2]).value == pytest.approx(30, rel=0.001)
    assert measure(calibration, "line", interior[1:3]).value == pytest.approx(20, rel=0.001)
    polygon = measure(calibration, "polygon", interior)
    assert polygon.value == pytest.approx(600, rel=0.001)
    assert polygon.perimeter == pytest.approx(100, rel=0.001)
    assert measure(calibration, "angle", interior[:3]).value == pytest.approx(90, abs=1e-8)
    np.testing.assert_allclose(calibration.transform(PHOTO_REFERENCE), REFERENCE_MM, atol=1e-10)
    np.testing.assert_allclose(project(calibration.inverse, REFERENCE_MM), PHOTO_REFERENCE, atol=1e-9)
    assert not polygon.outside


@pytest.mark.parametrize("strength", [0.001, 0.004, 0.011])
def test_controlled_perspective_rectification(strength):
    transform = np.array([[8, 2, 220], [-1, 10, 170], [strength, -0.8 * strength, 1]])
    source = project(transform, REFERENCE_MM)
    calibration = calibrate("planar", source, 100, 60)
    x, y = np.meshgrid(np.linspace(0, 100, 20), np.linspace(0, 60, 15))
    grid = np.column_stack((x.ravel(), y.ravel()))
    np.testing.assert_allclose(calibration.transform(project(transform, grid)), grid, atol=2e-10)


def test_large_coordinate_offset_remains_stable():
    shifted = np.asarray(PHOTO_REFERENCE, dtype=np.float64) + [2e7, 3e7]
    calibration = calibrate("planar", shifted, 100, 60)
    points = np.asarray(synthetic_points(INTERIOR_MM)) + [2e7, 3e7]
    np.testing.assert_allclose(calibration.transform(points), INTERIOR_MM, atol=1e-7)


@pytest.mark.parametrize(
    "corners",
    [
        [(0, 0), (50, 50), (50, 0), (0, 50)],
        [(0, 0), (0, 50), (50, 50), (50, 0)],
        [(0, 0), (50, 0), (50, 0), (0, 50)],
        [(0, 0), (50, 0), (100, 0.00001), (0, 50)],
        [(0, 0), (50, 0), (10, 10), (0, 50)],
        [(0, 0), (50, 0), (50, float("nan")), (0, 50)],
    ],
)
def test_invalid_corner_order_and_degenerate_reference(corners):
    with pytest.raises(GeometryError):
        calibrate("planar", corners, 100, 60)


@pytest.mark.parametrize("width", [0, -1, "x", float("inf"), True, 1e-60, 10**400])
def test_invalid_reference_dimensions(width):
    with pytest.raises(GeometryError):
        calibrate("scale", [(0, 0), (500, 0)], width)


def test_outside_and_horizon_warnings():
    calibration = calibrate("planar", PHOTO_REFERENCE, 100, 60)
    assert measure(calibration, "line", synthetic_points([(-1, 20), (4, 20)])).outside
    horizon = -calibration.matrix[2, 2] / calibration.matrix[2, 0]
    with pytest.raises(GeometryError, match="horizon"):
        measure(calibration, "line", [PHOTO_REFERENCE[0], (horizon, 0)])
    strong = calibrate("planar", [(0, 0), (400, 0), (225, 300), (175, 300)], 100, 60)
    assert "Strong perspective" in strong.warning
    with pytest.raises(GeometryError, match="extreme"):
        calibrate("planar", [(0, 0), (400, 0), (202, 300), (198, 300)], 100, 60)


def test_polygon_concavity_and_invalid_edges():
    calibration = calibrate("scale", [(0, 0), (10, 0)], 10)
    result = measure(calibration, "polygon", [(0, 0), (4, 0), (2, 2), (4, 4), (0, 4)])
    assert result.value == pytest.approx(12)
    cases = (
        [(0, 0), (4, 4), (4, 0), (0, 4)],
        [(0, 0), (4, 0), (2, 0), (4, 4), (0, 4)],
        [(0, 0), (4, 0), (0, 4), (0, 0)],
        [(0, 0), (4, 0), (4, 0), (0, 4)],
    )
    for points in cases:
        with pytest.raises(GeometryError):
            measure(calibration, "polygon", points)
