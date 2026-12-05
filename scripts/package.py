import os
import platform
import subprocess
import sys
import sysconfig
import tarfile
from argparse import ArgumentParser
from importlib.metadata import distribution
from pathlib import Path
from shutil import copy2, copytree, rmtree
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("numpy", "opencv-python-headless", "Pillow", "PySide6-Essentials", "shiboken6", "pyinstaller")


def collect_notices(destination):
    for key in MODULES:
        package = distribution(key)
        for file in package.files or ():
            upper = file.name.upper()
            is_notice = any(token in upper for token in ("LICENSE", "COPYING", "NOTICE", "COPYRIGHT"))
            if not is_notice or not package.locate_file(file).is_file():
                continue
            if len(file.parts) < 2:
                continue
            output = destination / f"{key}-{package.version}" / Path(*file.parts[1:])
            output.parent.mkdir(parents=True, exist_ok=True)
            copy2(package.locate_file(file), output)

    candidates = (Path(sysconfig.get_path("stdlib")) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE.txt")
    for candidate in candidates:
        if candidate.is_file():
            directory = destination / f"CPython-{platform.python_version()}"
            directory.mkdir(parents=True, exist_ok=True)
            copy2(candidate, directory / "LICENSE.txt")
            break


def build(dist, work):
    dist, work = dist.resolve(), work.resolve()
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--distpath",
            str(dist),
            "--workpath",
            str(work),
            str(ROOT / "metric.spec"),
        ],
        cwd=ROOT,
        check=True,
    )
    bundle = dist / "Metric"
    executable = bundle / ("Metric.exe" if sys.platform == "win32" else "Metric")
    environment = dict(
        os.environ, QT_QPA_PLATFORM="offscreen", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1"
    )
    subprocess.run([str(executable), "--smoke"], cwd=dist, env=environment, timeout=30, check=True)
    for filename in (
        "LICENSE",
        "THIRD_PARTY_NOTICES.md",
        "README.md",
        "QUICK_START.md",
        "TECHNICAL_PAPER.md",
    ):
        copy2(ROOT / filename, bundle / filename)
    copytree(ROOT / "results", bundle / "results")
    notices = bundle / "third-party-licenses"
    if notices.exists():
        rmtree(notices)
    collect_notices(notices)
    system = "Windows" if sys.platform == "win32" else platform.system()
    machine = "x64" if platform.machine().lower() in {"x86_64", "amd64"} else platform.machine()
    stem = f"Metric-1.0.0-{system}-{machine}"
    if sys.platform == "win32":
        archive = dist / f"{stem}.zip"
        with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=5) as zip_file:
            for path in sorted(bundle.rglob("*")):
                if path.is_file():
                    zip_file.write(path, path.relative_to(dist))
        with ZipFile(archive) as zip_file:
            if zip_file.testzip() is not None:
                raise OSError("The package ZIP failed its CRC check.")
    else:
        archive = dist / f"{stem}.tar.gz"
        with tarfile.open(archive, "w:gz", compresslevel=5) as tar:
            tar.add(bundle, arcname=bundle.name)
        with tarfile.open(archive, "r:gz") as tar:
            if "Metric/Metric" not in tar.getnames():
                raise OSError("The native executable is missing from the package.")
    print(archive)


def main():
    parser = ArgumentParser(description="Build, smoke-test, and archive Metric on the current system.")
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    parser.add_argument("--work", type=Path, default=ROOT / "build")
    options = parser.parse_args()
    build(options.dist, options.work)


if __name__ == "__main__":
    main()
