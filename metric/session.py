import json
import os
import re
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

import numpy as np

from metric.geometry import KINDS, UNITS, Calibration, GeometryError, calibrate, points_array
from metric.imaging import ImageError, load_photo

FORMAT_VERSION = 1
MAX_ANNOTATIONS = 256
MAX_SESSION_BYTES = 8 * 1024**2


class SessionError(ValueError):
    pass


class RelinkRequired(SessionError):
    def __init__(self, path, reason):
        super().__init__(str(reason))
        self.path = path


@dataclass(frozen=True)
class Annotation:
    id: str
    kind: str
    name: str
    points: tuple

    @classmethod
    def create(cls, kind, name, points):
        return cls(uuid4().hex, kind, name, tuple(map(tuple, points)))


@dataclass(frozen=True)
class State:
    calibration: Calibration | None = None
    annotations: tuple = ()
    unit: str = "mm"


class History:
    def __init__(self, state=None):
        self.reset(state)

    def reset(self, state=None):
        self.state = state if state is not None else State()
        self.past = []
        self.future = []

    def commit(self, **changes):
        upcoming = replace(self.state, **changes)
        self.past.append(self.state)
        self.past = self.past[-64:]
        self.state = upcoming
        self.future.clear()

    def undo(self):
        if self.past:
            self.future.append(self.state)
            self.state = self.past.pop()

    def redo(self):
        if self.future:
            self.past.append(self.state)
            self.state = self.future.pop()


def atomic_write(path, writer):
    path = Path(path)
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
            temporary = Path(stream.name)
            writer(stream)
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def save_session(path, photo, state):
    path = Path(path).resolve()
    try:
        image_path = os.path.relpath(photo.path, path.parent)
    except ValueError:
        image_path = str(photo.path)
    calibration = state.calibration
    document = {
        "format": "metric-session",
        "version": FORMAT_VERSION,
        "image": {
            "path": image_path,
            "sha256": photo.fingerprint,
            "width": photo.width,
            "height": photo.height,
        },
        "unit": state.unit,
        "calibration": None
        if calibration is None
        else {
            "mode": calibration.mode,
            "points": calibration.points,
            "width_mm": calibration.width_mm,
            "height_mm": calibration.height_mm,
        },
        "annotations": [vars(annotation) for annotation in state.annotations],
    }
    encoded = (json.dumps(document, allow_nan=False, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    atomic_write(path, lambda stream: stream.write(encoded))


def check_points(points, bounds, counts):
    array = points_array(points, *counts)
    if np.any(array < -0.5) or np.any(array > np.asarray(bounds) - 0.5):
        raise SessionError("An annotation or reference point lies outside the source image.")
    return tuple(map(tuple, array.tolist()))


def read_session(path, replacement=None):
    path = Path(path).resolve()
    try:
        with path.open("rb") as stream:
            encoded = stream.read(MAX_SESSION_BYTES + 1)
        if len(encoded) > MAX_SESSION_BYTES:
            raise SessionError("The session exceeds the 8 MiB limit.")
        document = json.loads(encoded)
        if (
            not isinstance(document, dict)
            or document.get("format") != "metric-session"
            or type(document.get("version")) is not int
            or document["version"] != FORMAT_VERSION
        ):
            raise SessionError("This is not a supported Metric session version.")
        image = document["image"]
        reference = image["path"]
        fingerprint = image["sha256"]
        bounds = image["width"], image["height"]
        if (
            not isinstance(reference, str)
            or not reference
            or "\x00" in reference
            or not isinstance(fingerprint, str)
            or not re.fullmatch(r"[a-f0-9]{64}", fingerprint)
            or any(type(size) is not int or not 2 <= size <= 32768 for size in bounds)
        ):
            raise SessionError("The session’s image reference is invalid.")
        unit = document["unit"]
        if not isinstance(unit, str) or unit not in UNITS:
            raise SessionError("The session uses an unsupported measurement unit.")
        specification = document["calibration"]
        calibration = None
        if specification is not None:
            mode = specification["mode"]
            size = 2 if mode == "scale" else 4
            points = check_points(specification["points"], bounds, (size, size))
            calibration = calibrate(mode, points, specification["width_mm"], specification["height_mm"])
        raw = document["annotations"]
        if not isinstance(raw, list) or len(raw) > MAX_ANNOTATIONS or (raw and calibration is None):
            raise SessionError("The session’s annotations are invalid.")
        identifiers = set()
        annotations = []
        for record in raw:
            identifier, kind, name = record["id"], record["kind"], record["name"]
            if (
                not isinstance(identifier, str)
                or not re.fullmatch(r"[a-f0-9]{32}", identifier)
                or identifier in identifiers
                or not isinstance(kind, str)
                or kind not in KINDS
                or not isinstance(name, str)
                or not 1 <= len(name.strip()) <= 80
                or not name.isprintable()
            ):
                raise SessionError("An annotation has an invalid ID, type, or name.")
            identifiers.add(identifier)
            points = check_points(record["points"], bounds, KINDS[kind])
            annotations.append(Annotation(identifier, kind, name, points))
    except GeometryError as exc:
        raise SessionError(f"Invalid session geometry. {exc}") from exc
    except SessionError:
        raise
    except (OSError, KeyError, TypeError, ValueError, RecursionError) as exc:
        raise SessionError("The session file is unreadable or malformed.") from exc
    try:
        photo = load_photo(replacement or (path.parent / reference), expected=fingerprint)
    except (ImageError, OSError, RuntimeError) as exc:
        raise RelinkRequired(reference, exc) from exc
    if (photo.width, photo.height) != bounds:
        raise SessionError("The source image dimensions do not match the session.")
    return photo, State(calibration, tuple(annotations), unit)
