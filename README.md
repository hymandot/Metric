# Metric

Metric is an offline desktop tool for measuring planar objects in photos. Set a physical scale or rectify perspective against a rectangular reference, then measure distances, polyline lengths, angles, polygon perimeters, and polygon areas. The interface opens with a synthetic bench scene you can explore before importing an image.

Metric targets Windows x86-64, with Linux as a secondary platform. It runs locally on the CPU and keeps your images and sessions on disk.

## Start the application

**Windows portable build.** Download the `Metric-1.0.0-Windows-x64` artifact from a successful GitHub Actions run. Extract the ZIP and open `Metric/Metric.exe`. Keep the `_internal` directory beside the executable. This package includes Python and Qt.

**From source.** Use 64-bit Python 3.12 and run the following from the repository root. CI pins 3.12.10 on Windows and 3.12.14 on Linux. The dependency files pin the application libraries and the development tools.

Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m metric
```

Linux

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m metric
```

Add an image or session path to open it at launch. Use `--blank` to skip the sample. Linux desktop mode needs the usual Qt platform libraries for the desktop session, such as `libxcb-cursor0` for X11 on Ubuntu. The automated test suite uses Qt’s offscreen plugin.

## Workflow

1. **Import.** Open or drop a PNG, JPEG, BMP, or TIFF. Metric applies EXIF orientation, including mirrored orientations. It opens the first frame of multipage images.
2. **Calibrate.** Set a two-point length for a front-facing photo, or enter the known width and height of a rectangle after marking its corners clockwise from the upper-left.
3. **Measure.** Choose Line, Polyline, Angle, or Polygon. Select an existing annotation to drag its vertices, rename it, edit exact pixel coordinates, or delete it.
4. **Save and export.** Save a `.metric.json` session, export measurement values and status to CSV, or export the active view and its measurements to PNG.

For four-point calibration, place the upper-left, upper-right, lower-right, then lower-left corners of the reference. In **Rectified** view, verify the reference crop before measuring. See the [desktop quick-start guide](QUICK_START.md) for shortcuts.

## Viewing and data

- **Original** shows the oriented photograph. **Rectified** shows the four-point reference rectangle as a front-facing crop. Marking points in either view stores coordinates in oriented source-image pixels.
- The display unit can be millimeters, centimeters, meters, or inches. Angles use degrees. Changing units converts displayed and exported values.
- Session files store calibration, annotations, units, and a linked image path with its SHA-256 fingerprint. Keep the image and session together. If the image moves, select the same file when prompted and save to update the path.
- Source limits are 32 megapixels, 32,768 pixels per side, and 128 MiB compressed. The interactive preview is limited to 2,200 pixels per side and 3.4 megapixels. PNG export uses up to 4,096 pixels per side and 12 megapixels. Transparent inputs are composited onto dark gray for the canvas and PNG output.
- CSV uses UTF-8 with a BOM. Rows outside the reference carry `outside_reference`. Annotations invalid under the current calibration have an empty measurement value and an error in the status field. Session and export files are written atomically.

## Accuracy and scope

The reference and all measured features must occupy the same plane. For perspective correction, use a rigid rectangle with verified dimensions and place its corners precisely. Measure within the reference whenever possible. A four-point homography accounts for planar perspective. Camera lens distortion, depth differences, focus, sampling, and imprecise clicks can affect measurements. Two-point mode assumes near-uniform image scale. See the [technical paper](TECHNICAL_PAPER.md) for the model, experimental results, and limitations.

## Develop, test, and build

Activate the virtual environment before running these commands, or use its absolute Python path. The system needs internet access to install the pinned wheels once. The application and packaged builds work offline.

```sh
python -m pip install -r requirements-dev.txt
python -m pip check
python -m ruff format --check .
python -m ruff check .
python -m pytest
python -m scripts.validate --json build-results/synthetic-validation.json
python -m scripts.benchmark --runs 5 --json build-results/benchmark.json
python -m scripts.package
```

Build on the target operating system. The packaging command uses PyInstaller, smoke-tests the executable offscreen, copies notices and guides, and creates a portable ZIP on Windows or a native tar.gz archive on Linux in `dist/`. The GitHub Actions workflow runs tests, scientific validation, and benchmarks on Ubuntu and native Windows runners. The Windows job uploads the checked portable ZIP. Linux binaries depend on the host’s compatible glibc and desktop libraries. The application uses deterministic analytical coordinates for the synthetic validation. The `metric/assets/` directory includes paired scenes and sessions for both perspective and two-point measurements. Regenerate the examples with `python -m scripts.generate_example`. Asset typography can vary with platform fonts.

## Technology

Metric uses PySide6 for the desktop, OpenCV for image rectification, and NumPy for numerical operations. The two-point calibration computes a physical scale. The four-point workflow uses a planar homography to rectify a known rectangle and map image pixels to its physical plane.

## Project map

| Location | Responsibility |
| --- | --- |
| `metric/geometry.py` | Calibration, projective mapping, measurements, and geometric checks |
| `metric/imaging.py` | Oriented source decoding, bounded raster previews, and OpenCV rectification |
| `metric/viewport.py`, `metric/canvas.py`, `metric/overlay.py` | Viewport transforms, editing gestures, and annotation drawing |
| `metric/session.py`, `metric/exporting.py`, `metric/png_export.py` | Undo history, versioned sessions, CSV, and PNG |
| `metric/window.py`, `metric/widgets.py`, `metric/theme.py` | The single-window desktop interface |
| `tests/`, `scripts/`, `results/` | Regression tests, reproduction scripts, and recorded measurements |
| `.github/workflows/metric.yml` | Linux and Windows verification and Windows artifact packaging |

[MIT license](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
