import os
import sys
from argparse import ArgumentParser
from pathlib import Path


def create_application(args=None):
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")

    import cv2
    from PySide6.QtWidgets import QApplication

    from metric.theme import configure

    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    app = QApplication(args or [])
    app.setApplicationName("Metric")
    app.setApplicationVersion("1.0.0")
    configure(app)
    return app


def main(args=None):
    parser = ArgumentParser(prog="Metric", description="Offline precision image measurement.")
    parser.add_argument("path", nargs="?", type=Path, help="Image or Metric session to open.")
    parser.add_argument("--blank", action="store_true", help="Start without the synthetic sample.")
    parser.add_argument("--smoke", action="store_true", help="Start and render once, then quit.")
    options = parser.parse_args(sys.argv[1:] if args is None else args)
    app = create_application()
    from PySide6.QtCore import QTimer

    from metric.window import MainWindow

    window = MainWindow(sample=not (options.blank or options.path))
    window.show()
    if options.path:
        if options.path.suffix.lower() == ".json":
            QTimer.singleShot(0, lambda: window.open_session(options.path))
        else:
            QTimer.singleShot(0, lambda: window.open_image(options.path))
    if options.smoke:

        def smoke():
            app.exit(int(window.grab().isNull() or (not options.blank and window.photo is None)))

        QTimer.singleShot(0, smoke)
    return app.exec()
