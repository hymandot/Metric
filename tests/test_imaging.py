import cv2
import numpy as np
import pytest
from PIL import Image

from metric.geometry import calibrate, project
from metric.imaging import ImageError, load_photo, rectify
from metric.synthetic import PHOTO_REFERENCE, REFERENCE_MM, synthetic_transform


@pytest.mark.parametrize("extension", ["png", "jpg", "bmp", "tiff"])
def test_supported_formats(tmp_path, extension):
    path = tmp_path / f"測定.{extension}"
    Image.new("RGB", (95, 55), "#4276b1").save(path)
    photo = load_photo(path)
    assert (photo.width, photo.height) == (95, 55)
    assert photo.rgb.shape == (55, 95, 3)
    np.testing.assert_allclose(photo.rgb[27, 47], [66, 118, 177], atol=2)


@pytest.mark.parametrize("extension", ["jpg", "png", "tiff"])
@pytest.mark.parametrize("orientation", [2, 6, 8])
def test_exif_orientation_dimensions_and_content(tmp_path, extension, orientation):
    path = tmp_path / f"orient.{extension}"
    image = Image.new("RGB", (36, 24), "#0022dd")
    image.paste("#ffee11", (0, 0, 12, 12))
    image.getexif()[274] = orientation
    image.save(path, exif=image.getexif())
    loaded = load_photo(path)
    expected = (36, 24) if orientation == 2 else (24, 36)
    assert (loaded.width, loaded.height) == expected
    assert loaded.rgb.shape == (expected[1], expected[0], 3)
    x, y = {2: (29, 4), 6: (19, 4), 8: (4, 30)}[orientation]
    np.testing.assert_allclose(loaded.rgb[y, x], [255, 238, 17], atol=33)


def test_preview_preserves_oriented_full_resolution_coordinates(tmp_path):
    path = tmp_path / "large.png"
    Image.new("RGB", (2713, 1517)).save(path)
    loaded = load_photo(path, edge=400, pixels=95000)
    assert (loaded.width, loaded.height) == (2713, 1517)
    height, width = loaded.rgb.shape[:2]
    assert width <= 400 and height * width <= 95000
    np.testing.assert_allclose(
        project(loaded.original_to_preview, [(-0.5, -0.5), (2712.5, 1516.5)]),
        [[-0.5, -0.5], [width - 0.5, height - 0.5]],
        atol=1e-12,
    )


def test_image_rectification_recovers_projected_color_targets(tmp_path):
    points = [(18, 12), (80, 14), (26, 42), (71, 48)]
    colors = [(245, 23, 36), (63, 227, 70), (25, 30, 240), (221, 175, 28)]
    plane = np.zeros((601, 1001, 3), dtype=np.uint8)
    for (x, y), color in zip(points, colors, strict=True):
        cv2.circle(plane, (x * 10, y * 10), 18, color, -1)
    original = cv2.warpPerspective(plane, synthetic_transform() @ np.diag([0.1, 0.1, 1]), (1440, 1000))
    path = tmp_path / "plane.png"
    Image.fromarray(original).save(path)
    calibration = calibrate("planar", PHOTO_REFERENCE, 100, 60)
    corrected, image_matrix = rectify(load_photo(path, edge=720), calibration)
    targets = project(image_matrix, project(synthetic_transform(), points))
    for (x, y), color in zip(np.rint(targets).astype(int), colors, strict=True):
        np.testing.assert_allclose(corrected[y, x], color, atol=4)
    height, width = corrected.shape[:2]
    assert width / height == pytest.approx(100 / 60, rel=0.01)
    np.testing.assert_allclose(
        project(image_matrix, PHOTO_REFERENCE),
        np.asarray(REFERENCE_MM) * [(width - 1) / 100, (height - 1) / 60],
        atol=1e-8,
    )


def test_import_rejects_malformed_and_oversize_images(tmp_path):
    damaged = tmp_path / "bad.jpg"
    damaged.write_bytes(b"not an image")
    with pytest.raises(ImageError):
        load_photo(damaged)
    large = tmp_path / "large.png"
    Image.new("1", (8001, 4000)).save(large)
    with pytest.raises(ImageError, match="32 megapixels"):
        load_photo(large)


def test_transparent_png_is_composited(tmp_path):
    path = tmp_path / "alpha.png"
    Image.new("RGBA", (16, 16), (255, 0, 0, 0)).save(path)
    np.testing.assert_array_equal(load_photo(path).rgb[0, 0], [28, 33, 39])
