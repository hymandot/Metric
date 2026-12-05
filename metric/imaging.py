from dataclasses import dataclass
from hashlib import file_digest
from math import floor, sqrt
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_SOURCE_PIXELS = 32_000_000
MAX_FILE_BYTES = 128 * 1024**2
PREVIEW_EDGE = 2200
PREVIEW_PIXELS = 3_400_000
EXPORT_EDGE = 4096
EXPORT_PIXELS = 12_000_000
FORMATS = {"PNG", "JPEG", "BMP", "TIFF"}


class ImageError(ValueError):
    pass


@dataclass(frozen=True)
class Photo:
    path: Path
    width: int
    height: int
    fingerprint: str
    rgb: np.ndarray

    @property
    def original_to_preview(self):
        height, width = self.rgb.shape[:2]
        return raster_transform(self.width, self.height, width, height)


def raster_transform(source_w, source_h, target_w, target_h):
    scale_x, scale_y = target_w / source_w, target_h / source_h
    return np.array(
        [[scale_x, 0, (scale_x - 1) / 2], [0, scale_y, (scale_y - 1) / 2], [0, 0, 1]], dtype=np.float64
    )


def bounded_size(width, height, edge, pixels):
    ratio = min(1.0, edge / max(width, height), sqrt(pixels / (width * height)))
    return max(1, floor(width * ratio)), max(1, floor(height * ratio))


def load_photo(path, *, edge=PREVIEW_EDGE, pixels=PREVIEW_PIXELS, expected=None):
    path = Path(path).resolve()
    try:
        with path.open("rb") as stream:
            if path.stat().st_size > MAX_FILE_BYTES:
                raise ImageError("The source file exceeds the 128 MiB limit.")
            with Image.open(stream) as source:
                if source.format not in FORMATS:
                    raise ImageError("Choose a PNG, JPEG, BMP, or TIFF image.")
                original_width, original_height = source.size
                if (
                    original_width * original_height > MAX_SOURCE_PIXELS
                    or max(original_width, original_height) > 32768
                ):
                    raise ImageError("Choose an image up to 32 megapixels and 32,768 pixels per side.")
                orientation = source.getexif().get(274, 1)
                rotated = source.format != "TIFF" and orientation in (5, 6, 7, 8)
                width, height = (original_height, original_width) if rotated else source.size
                target = bounded_size(width, height, edge, pixels)
                if width < 2 or height < 2:
                    raise ImageError("The image must be at least 2 × 2 pixels.")
                stream.seek(0)
                fingerprint = file_digest(stream, "sha256").hexdigest()
                if expected is not None and fingerprint != expected:
                    raise ImageError("The selected source image differs from the session’s original.")
                stream.seek(0)
                source.load()
                ImageOps.exif_transpose(source, in_place=True)
                oriented = source
                if oriented.mode in ("I;16", "I;16L", "I;16B", "I;16N"):
                    samples = np.asarray(oriented, dtype=np.uint16)
                    oriented = Image.fromarray((samples >> 8).astype(np.uint8))
                if "A" in oriented.getbands() or "transparency" in oriented.info:
                    surface = Image.new("RGB", oriented.size, (28, 33, 39))
                    rgba = oriented if oriented.mode == "RGBA" else oriented.convert("RGBA")
                    surface.paste(rgba, mask=rgba.getchannel("A"))
                    oriented = surface
                elif oriented.mode != "RGB":
                    oriented = oriented.convert("RGB")
                if oriented.size != target:
                    oriented = oriented.resize(target, Image.Resampling.LANCZOS)
                rgb = np.asarray(oriented)
    except Image.DecompressionBombError as exc:
        raise ImageError("This image exceeds the safe decode limit.") from exc
    except (OSError, UnidentifiedImageError, SyntaxError, EOFError, OverflowError) as exc:
        raise ImageError(f"Could not read the image: {path.name}.") from exc
    return Photo(path, width, height, fingerprint, rgb)


def rectify(photo, calibration, *, edge=PREVIEW_EDGE, pixels=PREVIEW_PIXELS):
    source = np.asarray(calibration.points)
    widths = np.linalg.norm(source[[1, 2]] - source[[0, 3]], axis=1)
    heights = np.linalg.norm(source[[3, 2]] - source[[0, 1]], axis=1)
    width_mm, height_mm = calibration.width_mm, calibration.height_mm
    density = max(float(widths.max()) / width_mm, float(heights.max()) / height_mm)
    width, height = bounded_size(
        max(2, round(width_mm * density)), max(2, round(height_mm * density)), edge, pixels
    )
    width, height = max(2, width), max(2, height)
    plane_to_raster = np.diag([(width - 1) / width_mm, (height - 1) / height_mm, 1.0])
    original_to_raster = plane_to_raster @ calibration.matrix
    preview_to_raster = original_to_raster @ np.linalg.inv(photo.original_to_preview)
    try:
        rgb = cv2.warpPerspective(
            photo.rgb, preview_to_raster, (width, height), flags=cv2.INTER_LINEAR, borderValue=(28, 33, 39)
        )
    except cv2.error as exc:
        raise ImageError("OpenCV could not render the rectified reference.") from exc
    return rgb, original_to_raster
