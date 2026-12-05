import numpy as np
from PySide6.QtCore import QIODevice, QRectF, QSaveFile
from PySide6.QtGui import QPainter

from metric.canvas import qt_image
from metric.imaging import EXPORT_EDGE, EXPORT_PIXELS, load_photo, rectify
from metric.overlay import draw_measurement, draw_reference


def export_png(path, photo, state, *, rectified=False):
    source = load_photo(photo.path, edge=EXPORT_EDGE, pixels=EXPORT_PIXELS, expected=photo.fingerprint)
    if rectified:
        rgb, matrix = rectify(source, state.calibration, edge=EXPORT_EDGE, pixels=EXPORT_PIXELS)
    else:
        rgb, matrix = source.rgb, source.original_to_preview
    image = qt_image(rgb)
    image.setText(
        "Description", "Metric planar measurements. Values depend on the calibration and source image."
    )
    paint = QPainter(image)
    paint.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint.translate(0.5, 0.5)
    scale = float(np.clip(max(image.width(), image.height()) / 1050, 0.8, 3.5))
    bounds = QRectF(0, 0, image.width(), image.height())
    if state.calibration and not rectified:
        draw_reference(paint, matrix, state.calibration.points, scale)
    for annotation in state.annotations:
        draw_measurement(
            paint, matrix, annotation, state.calibration, state.unit, scale, bounds=bounds, export=True
        )
    paint.end()
    output = QSaveFile(str(path))
    if not output.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError(output.errorString())
    if not image.save(output, "PNG"):
        output.cancelWriting()
        raise OSError("Qt could not encode the annotated PNG.")
    if not output.commit():
        raise OSError(output.errorString())
