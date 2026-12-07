# Third-party notices

Metric’s first-party code and synthetic example assets are provided under [MIT](LICENSE). Binary builds also contain third-party libraries. The packaging script copies the notices present in the pinned distributions into `third-party-licenses/`. Those license texts and component-specific terms govern the included libraries.

| Component | Role and license information |
| --- | --- |
| Qt for Python (PySide6 Essentials and Shiboken6) 6.8.3 | Dynamically loaded Python bindings and Qt runtime. Consult the corresponding LGPLv3, GPL, and module-specific notices. [Qt for Python licensing](https://doc.qt.io/qtforpython-6/licenses.html) · [Qt/PySide source](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.8.3) · [Qt library source](https://download.qt.io/official_releases/qt/6.8/6.8.3/submodules/) |
| NumPy 2.2.6 | BSD-3-Clause. Wheel builds can also include OpenBLAS and further components under their own terms. [License](https://github.com/numpy/numpy/blob/v2.2.6/LICENSE.txt) |
| OpenCV Python headless 4.12.0.88 | The wheel packaging is MIT, OpenCV is Apache-2.0, and bundled dependencies ship separate notices. [Wheel source](https://github.com/opencv/opencv-python/tree/4.12.0.88) · [OpenCV source](https://github.com/opencv/opencv/tree/4.12.0) |
| Pillow 13.0.0 | HPND-style license with additional terms for bundled codecs and libraries. [License and notices](https://github.com/python-pillow/Pillow/blob/13.0.0/LICENSE) |
| CPython 3.12 | Bundled interpreter and standard library under the PSF and component licenses. [CPython license](https://docs.python.org/3.12/license.html) |
| PyInstaller 6.16.0 | GPL-2.0-or-later with a bootloader exception for generated applications. [License and exception](https://github.com/pyinstaller/pyinstaller/blob/v6.16.0/COPYING.txt) |

The portable package uses an onedir build. Qt, its bindings, and other shared runtime libraries are separate files under `_internal`. This layout allows the bundled shared libraries to be inspected and replaced with compatible builds. Retain all notices when redistributing and follow the applicable component terms. Python, OpenCV and image codec source links above identify upstream versions. Wheel notices cover binary-specific components.
