import sys
from pathlib import Path

root = Path(SPECPATH)
assets = root / "metric" / "assets"
analysis = Analysis(
    [str(root / "run_metric.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(assets / "calibration-bench.jpg"), "metric/assets"),
        (str(assets / "calibration-bench.metric.json"), "metric/assets"),
        (str(assets / "front-facing-bench.jpg"), "metric/assets"),
        (str(assets / "front-facing-bench.metric.json"), "metric/assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    excludes=["tkinter", "pytest", "IPython", "matplotlib", "scipy", "pandas", "PIL.ImageQt"],
    noarchive=False,
)
bytecode = PYZ(analysis.pure)
executable = EXE(
    bytecode,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="Metric",
    debug=False,
    strip=False,
    upx=False,
    console=sys.platform != "win32",
    icon=str(assets / "metric.ico") if sys.platform == "win32" else None,
)
distribution = COLLECT(
    executable,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="Metric",
)
