from dataclasses import dataclass
from math import atan2, degrees

import numpy as np


class GeometryError(ValueError):
    pass


UNITS = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4}
KINDS = {"line": (2, 2), "polyline": (2, 256), "angle": (3, 3), "polygon": (3, 256)}


def points_array(points, minimum=1, maximum=256):
    try:
        array = np.asarray(points, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise GeometryError("Coordinates must be finite x/y pairs.") from exc
    if (
        array.ndim != 2
        or array.shape[1] != 2
        or not minimum <= len(array) <= maximum
        or not np.isfinite(array).all()
        or np.max(np.abs(array)) > 1e15
    ):
        raise GeometryError("Coordinates must be finite x/y pairs within the supported range.")
    return array


def cross(first, second):
    return float(first[0] * second[1] - first[1] * second[0])


def project(matrix, points, *, positive=False):
    points = points_array(points, maximum=100000)
    homogeneous = np.column_stack((points, np.ones(len(points))))
    mapped = homogeneous @ matrix.T
    weights = mapped[:, 2]
    tolerance = 1e-12 * (np.abs(homogeneous) @ np.abs(matrix[2]))
    if np.any(np.abs(weights) <= tolerance) or (positive and np.any(weights < 0)):
        raise GeometryError("The geometry reaches or crosses the projective horizon.")
    result = mapped[:, :2] / weights[:, None]
    if not np.isfinite(result).all() or np.max(np.abs(result)) > 1e15:
        raise GeometryError("The transformed coordinates exceed the supported range.")
    return result


def normalized(points):
    center = np.mean(points, axis=0)
    spread = np.mean(np.linalg.norm(points - center, axis=1))
    if spread < 1e-12:
        raise GeometryError("Reference points are too close together.")
    scale = np.sqrt(2.0) / spread
    matrix = np.array([[scale, 0, -scale * center[0]], [0, scale, -scale * center[1]], [0, 0, 1]])
    return (points - center) * scale, matrix


def homography(source, destination):
    source_n, source_matrix = normalized(source)
    destination_n, destination_matrix = normalized(destination)
    rows = []
    for (x, y), (u, v) in zip(source_n, destination_n, strict=True):
        rows.extend(([x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]))
    _, singular, vectors = np.linalg.svd(rows, full_matrices=True)
    if singular[-1] / singular[0] < 1e-7:
        raise GeometryError("Reference corners make the perspective transform unstable.")
    matrix = np.linalg.solve(destination_matrix, vectors[-1].reshape(3, 3) @ source_matrix)
    matrix /= np.linalg.norm(matrix[2])
    if (matrix @ np.append(source.mean(axis=0), 1.0))[2] < 0:
        matrix = -matrix
    forward = project(matrix, source, positive=True)
    backward = project(np.linalg.inv(matrix), destination)
    for result, expected in ((forward, destination), (backward, source)):
        extent = float(np.max(np.ptp(expected, axis=0)))
        if np.max(np.abs(result - expected)) > max(1e-9, extent * 1e-8):
            raise GeometryError("Reference reprojection failed the numerical stability check.")
    return matrix


def quad_order(source):
    edges = np.roll(source, -1, axis=0) - source
    lengths = np.linalg.norm(edges, axis=1)
    if np.min(lengths) < 2:
        raise GeometryError("Reference edges must span at least 2 image pixels.")
    turns = np.array([cross(edges[i], edges[(i + 1) % 4]) for i in range(4)])
    relative = turns / (lengths * np.roll(lengths, -1))
    if np.min(relative) <= 1e-4:
        raise GeometryError(
            "Place four distinct corners clockwise around the rectangle, starting at its upper-left."
        )
    if np.min(lengths) / np.max(lengths) < 1e-4:
        raise GeometryError("Reference sides are too disproportionate for stable calibration.")


def distortion(matrix, source):
    sample = np.vstack((source, (source + np.roll(source, -1, axis=0)) / 2, source.mean(axis=0)))
    transformed = project(matrix, sample, positive=True)
    weights = np.column_stack((sample, np.ones(len(sample)))) @ matrix[2]
    jacobians = (matrix[:2, :2] - transformed[:, :, None] * matrix[2, :2]) / weights[:, None, None]
    singular = np.linalg.svd(jacobians, compute_uv=False)
    anisotropy = float(np.max(singular[:, 0] / singular[:, 1]))
    local_scale = np.sqrt(np.prod(singular, axis=1))
    scale_ratio = float(np.max(local_scale) / np.min(local_scale))
    if max(anisotropy, scale_ratio) > 500:
        raise GeometryError("Perspective distortion is too extreme for a stable calibration.")
    if max(anisotropy, scale_ratio) > 6:
        return "Strong perspective distortion amplifies point-placement errors."
    return ""


@dataclass(frozen=True)
class Calibration:
    mode: str
    points: tuple
    width_mm: float
    height_mm: float | None
    matrix: np.ndarray
    inverse: np.ndarray
    warning: str

    def transform(self, points):
        return project(self.matrix, points, positive=self.mode == "planar")

    def outside(self, transformed):
        if self.mode != "planar":
            return False
        limits = np.array([self.width_mm, self.height_mm])
        tolerance = limits * 1e-8
        return bool(np.any((transformed < -tolerance) | (transformed > limits + tolerance)))


def dimension(value, unit):
    if isinstance(value, bool) or not isinstance(unit, str) or unit not in UNITS:
        raise GeometryError("Choose a supported unit and a positive reference dimension.")
    try:
        millimeters = float(value) * UNITS[unit]
    except (ValueError, TypeError, OverflowError) as exc:
        raise GeometryError("Enter a positive reference dimension.") from exc
    if not np.isfinite(millimeters) or not 1e-6 <= millimeters <= 1e9:
        raise GeometryError("Each reference dimension must be between 0.000001 and 1 billion mm.")
    return millimeters


def calibrate(mode, points, width, height=None, unit="mm"):
    if mode not in ("scale", "planar"):
        raise GeometryError("Unknown calibration mode.")
    number = 2 if mode == "scale" else 4
    source = points_array(points, number, number)
    width_mm = dimension(width, unit)
    height_mm = None
    warning = ""
    if mode == "scale":
        vector = source[1] - source[0]
        length = np.linalg.norm(vector)
        if length < 2:
            raise GeometryError("Reference points must be at least 2 image pixels apart.")
        scale = width_mm / length
        direction = vector / length
        rotation = np.array([[direction[0], direction[1]], [-direction[1], direction[0]]])
        matrix = np.eye(3)
        matrix[:2, :2] = scale * rotation
        matrix[:2, 2] = -matrix[:2, :2] @ source[0]
    else:
        height_mm = dimension(height, unit)
        quad_order(source)
        target = np.array([[0, 0], [width_mm, 0], [width_mm, height_mm], [0, height_mm]])
        try:
            matrix = homography(source, target)
            warning = distortion(matrix, source)
        except np.linalg.LinAlgError as exc:
            raise GeometryError("Could not solve a stable perspective transform.") from exc
    inverse = np.linalg.inv(matrix)
    matrix.setflags(write=False)
    inverse.setflags(write=False)
    return Calibration(
        mode, tuple(map(tuple, source.tolist())), width_mm, height_mm, matrix, inverse, warning
    )


def polygon_area(points):
    shifted = points - points[0]
    extent = float(np.max(np.ptp(shifted, axis=0)))
    if extent <= 0:
        raise GeometryError("A polygon needs three distinct vertices.")
    normalized_points = shifted / extent
    count = len(points)
    following = np.roll(normalized_points, -1, axis=0)
    first, second = np.triu_indices(count, 2)
    a, b = normalized_points[first], following[first]
    c, d = normalized_points[second], following[second]
    tolerance = 1e-12

    def signed(origin, end, other):
        edge, vector = end - origin, other - origin
        return edge[:, 0] * vector[:, 1] - edge[:, 1] * vector[:, 0]

    side_c, side_d = signed(a, b, c), signed(a, b, d)
    side_a, side_b = signed(c, d, a), signed(c, d, b)
    separated = (
        ((side_c > tolerance) & (side_d > tolerance))
        | ((side_c < -tolerance) & (side_d < -tolerance))
        | ((side_a > tolerance) & (side_b > tolerance))
        | ((side_a < -tolerance) & (side_b < -tolerance))
    )
    overlap = np.all(
        np.maximum(np.minimum(a, b), np.minimum(c, d))
        <= np.minimum(np.maximum(a, b), np.maximum(c, d)) + tolerance,
        axis=1,
    )
    adjacent = (second == first + 1) | ((first == 0) & (second == count - 1))
    if np.any(~adjacent & overlap & ~separated):
        raise GeometryError("Polygon sides must not cross or touch each other.")
    previous = np.roll(normalized_points, 1, axis=0)
    turns = signed(normalized_points, previous, following)
    reversal = np.sum((previous - normalized_points) * (following - normalized_points), axis=1)
    if np.any((np.abs(turns) <= tolerance) & (reversal > tolerance)):
        raise GeometryError("Polygon sides must not double back.")
    area = (
        abs(np.sum(normalized_points[:, 0] * following[:, 1] - normalized_points[:, 1] * following[:, 0]))
        / 2
    )
    if area <= tolerance:
        raise GeometryError("The polygon is too flat to measure an area.")
    return float(area * extent**2)


@dataclass(frozen=True)
class Result:
    value: float
    perimeter: float | None = None
    outside: bool = False


def measure(calibration, kind, points):
    if not isinstance(kind, str) or kind not in KINDS:
        raise GeometryError("Unknown measurement tool.")
    points = points_array(points, *KINDS[kind])
    result = calibration.transform(points)
    lengths = np.linalg.norm(np.diff(result, axis=0), axis=1)
    if np.any(lengths <= 1e-12):
        raise GeometryError("Consecutive measurement points must be distinct.")
    outside = calibration.outside(result)
    if kind == "angle":
        first, second = result[[0, 2]] - result[1]
        angle = degrees(atan2(abs(cross(first, second)), float(first @ second)))
        return Result(angle, outside=outside)
    if kind == "polygon":
        closing = np.linalg.norm(result[-1] - result[0])
        if closing <= 1e-12:
            raise GeometryError("Finish the polygon without repeating its first vertex.")
        return Result(polygon_area(result), float(lengths.sum() + closing), outside)
    return Result(float(lengths.sum()), outside=outside)


def format_value(value, unit, power=1):
    converted = value / UNITS[unit] ** power
    number = f"{converted:,.2f}" if 0.01 <= abs(converted) < 1e7 or converted == 0 else f"{converted:.3g}"
    return f"{number} {unit}{'²' if power == 2 else ''}"


def result_label(result, kind, unit):
    if kind == "angle":
        return f"{result.value:.2f}°"
    return format_value(result.value, unit, 2 if kind == "polygon" else 1)
