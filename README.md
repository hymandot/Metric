# Metric

[![Tests and Windows packaging](https://github.com/hymandot/Metric/actions/workflows/metric.yml/badge.svg?branch=main)](https://github.com/hymandot/Metric/actions/workflows/metric.yml)

Metric measures flat objects in photographs. Calibrate against a known length or rectangle, then measure distances, polyline lengths, angles, polygon perimeters, and areas. The desktop app works offline and opens with a synthetic bench scene so you can try both measuring and editing before importing a photo.

[Desktop guide](QUICK_START.md) · [Calibration and validation](TECHNICAL_PAPER.md)

## Open Metric

**Windows x64.** Open a successful [GitHub Actions run](https://github.com/hymandot/Metric/actions/workflows/metric.yml), download the `Metric-1.0.0-Windows-x64` artifact, and extract the portable ZIP inside it. Open `Metric/Metric.exe` and keep `_internal` beside the executable.

**From source.** Use 64-bit CPython 3.12. On Linux, install the Qt platform libraries for your X11 or Wayland session.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m metric
```

On Windows, create the environment with `py -3.12 -m venv .venv` and use `.\.venv\Scripts\python.exe` for the last two commands. Pass an image or session path to open it at launch, or use `--blank` to skip the sample.

## From a photo to a measurement

1. Open or drop a PNG, JPEG, BMP, or TIFF. Metric applies EXIF orientation and opens the first frame of a multipage image.
2. For a front-facing photo, mark a known length. For perspective correction, mark a rectangle's four corners clockwise from the upper-left and enter its actual width and height.
3. Choose Line, Polyline, Angle, or Polygon. Edit the annotation by dragging its vertices or entering exact source pixel coordinates.
4. Save a `.metric.json` session, export values and status to CSV, or export the annotated view to PNG.

`Original` displays the oriented photo. `Rectified` shows a front-facing crop of the reference rectangle. Both views save annotation points in the same source-image coordinates. Sessions link to the image by path and SHA-256 fingerprint, so keep the original image with the session.

The calibration reference and the measured features need to lie in the same plane. A homography accounts for planar perspective. Lens distortion, depth differences, and imprecise clicks can still affect the result. CSV flags measurements outside the reference and reports calculations that the current calibration cannot support.

## Implementation and verification

[`metric/geometry.py`](metric/geometry.py) handles calibration and measurement with NumPy. [`metric/imaging.py`](metric/imaging.py) uses OpenCV for rectification and builds bounded previews. [`metric/window.py`](metric/window.py) connects those pieces in PySide6, and [`metric/session.py`](metric/session.py) manages session data. Source images can be up to 32 megapixels and 128 MiB compressed. Interactive previews and PNG exports use separate size limits.

```sh
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m pytest
python -m scripts.validate --json build-results/synthetic-validation.json
python -m scripts.benchmark --runs 5 --json build-results/benchmark.json
```

Run the checks in the activated virtual environment. Use `python -m scripts.package` on the target operating system to build and smoke-test the PyInstaller bundle. The [sample sessions](metric/assets) cover both calibration modes. [Recorded results](results) document the synthetic validation and performance runs.

[MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
