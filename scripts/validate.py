import json
from argparse import ArgumentParser
from pathlib import Path

import numpy as np

from metric.geometry import GeometryError, calibrate, measure, project
from metric.synthetic import INTERIOR_MM, PHOTO_REFERENCE, REFERENCE_MM, synthetic_points

SEED = 82421
EXPECTED = np.array([30, 20, 100, 600, 90], dtype=np.float64)
METRICS = ("width_mm", "height_mm", "perimeter_mm", "area_mm2", "angle_deg")


def observations(calibration, interior):
    polygon = measure(calibration, "polygon", interior)
    return np.array(
        [
            measure(calibration, "line", interior[:2]).value,
            measure(calibration, "line", interior[1:3]).value,
            polygon.perimeter,
            polygon.value,
            measure(calibration, "angle", interior[:3]).value,
        ]
    )


def run(trials):
    corners = np.asarray(PHOTO_REFERENCE, dtype=np.float64)
    interior = synthetic_points(INTERIOR_MM)
    exact = calibrate("planar", corners, 100, 60)
    observed = observations(exact, interior)
    relative = np.abs(observed - EXPECTED) / EXPECTED
    if np.max(relative[:4]) >= 0.001:
        raise RuntimeError("The exact synthetic regression exceeded the 0.1% tolerance.")
    cases = {}
    unit_noise = np.random.default_rng(SEED).uniform(-1, 1, (trials, 4, 2))
    for amplitude in (1, 2, 5):
        errors = []
        rejected = 0
        for jitter in unit_noise:
            try:
                calibration = calibrate("planar", corners + jitter * amplitude, 100, 60)
                values = observations(calibration, interior)
            except GeometryError:
                rejected += 1
            else:
                errors.append(np.abs(values - EXPECTED) / EXPECTED * 100)
        table = np.asarray(errors, dtype=np.float64)
        cases[str(amplitude)] = {
            "accepted": len(errors),
            "rejected": rejected,
            "absolute_relative_error_percent": {
                key: {
                    "median": float(np.median(column)),
                    "p95": float(np.percentile(column, 95)),
                    "max": float(column.max()),
                }
                for key, column in zip(METRICS, table.T, strict=True)
            },
        }
    x, y = np.meshgrid(np.linspace(0, 100, 20), np.linspace(0, 60, 15))
    grid = np.column_stack((x.ravel(), y.ravel()))
    stability = []
    for strength in (0.001, 0.004, 0.011):
        matrix = np.array([[8, 2, 220], [-1, 10, 170], [strength, -0.8 * strength, 1]])
        calibration = calibrate("planar", project(matrix, REFERENCE_MM), 100, 60)
        error = np.linalg.norm(calibration.transform(project(matrix, grid)) - grid, axis=1)
        stability.append(
            {
                "perspective_strength": strength,
                "points": len(grid),
                "max_euclidean_error_mm": float(error.max()),
                "warnings": calibration.warning,
            }
        )
    return {
        "seed": SEED,
        "trials_per_amplitude": trials,
        "reference_image_points_px": PHOTO_REFERENCE,
        "exact": {
            name: {
                "expected": float(target),
                "observed": float(value),
                "relative_error_percent": float(error * 100),
            }
            for name, target, value, error in zip(METRICS, EXPECTED, observed, relative, strict=True)
        },
        "reference_jitter_uniform_independent_px": cases,
        "controlled_transform_grid_recovery": stability,
    }


def main():
    parser = ArgumentParser(description="Reproduce Metric’s synthetic scientific validation.")
    parser.add_argument("--trials", type=int, default=2000)
    parser.add_argument("--json", type=Path)
    options = parser.parse_args()
    if options.trials < 1:
        parser.error("--trials must be positive")
    result = json.dumps(run(options.trials), indent=2) + "\n"
    if options.json:
        options.json.parent.mkdir(parents=True, exist_ok=True)
        options.json.write_text(result, encoding="utf-8")
    print(result, end="")


if __name__ == "__main__":
    main()
