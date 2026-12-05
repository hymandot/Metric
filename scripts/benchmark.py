import json
import os
import platform
import subprocess
import sys
from argparse import ArgumentParser
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter


def peak_rss_bytes():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class ProcessMemory(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("pageFaultCount", wintypes.DWORD),
                ("peakWorkingSetSize", ctypes.c_size_t),
                ("workingSetSize", ctypes.c_size_t),
                ("quotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("quotaPagedPoolUsage", ctypes.c_size_t),
                ("quotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("quotaNonPagedPoolUsage", ctypes.c_size_t),
                ("pagefileUsage", ctypes.c_size_t),
                ("peakPagefileUsage", ctypes.c_size_t),
            ]

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ProcessMemory),
            wintypes.DWORD,
        ]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = ProcessMemory()
        counters.cb = ctypes.sizeof(counters)
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return int(counters.peakWorkingSetSize)

    if sys.platform.startswith("linux"):
        for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) * 1024

    import resource

    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value * (1 if sys.platform == "darwin" else 1024)


def child(mode, workspace, started):
    from metric.app import create_application
    from metric.geometry import calibrate, project
    from metric.imaging import load_photo
    from metric.png_export import export_png
    from metric.sample import sample_project
    from metric.session import Annotation, State
    from metric.window import MainWindow

    app = create_application()
    if mode == "startup":
        window = MainWindow()
        window.show()
        app.processEvents()
        if window.grab().isNull() or window.photo is None:
            raise RuntimeError("The sample window did not render.")
        output = {"start_to_first_frame_s": perf_counter() - started}
    elif mode == "sample":
        step = perf_counter()
        photo, state = sample_project()
        decode = perf_counter() - step
        window = MainWindow(sample=False)
        window.replace_workspace(photo, state)
        window.show()
        app.processEvents()
        step = perf_counter()
        window.switch_view("rectified")
        app.processEvents()
        rectify = perf_counter() - step
        step = perf_counter()
        export_png(workspace / "sample-annotated.png", photo, state)
        output = {
            "load_and_calibrate_s": decode,
            "rectify_and_repaint_s": rectify,
            "annotated_png_s": perf_counter() - step,
        }
    else:
        step = perf_counter()
        photo = load_photo(workspace / "large.tiff")
        decode = perf_counter() - step
        points = ((500, 300), (7350, 410), (7100, 3640), (850, 3700))
        calibration = calibrate("planar", points, 100, 60)
        vertices = project(calibration.inverse, [(35, 20), (65, 20), (65, 40), (35, 40)])
        annotation = Annotation.create("polygon", "Benchmark footprint", vertices.tolist())
        state = State(calibration, (annotation,))
        window = MainWindow(sample=False)
        window.replace_workspace(photo, state)
        window.show()
        app.processEvents()
        step = perf_counter()
        window.switch_view("rectified")
        app.processEvents()
        rectify = perf_counter() - step
        step = perf_counter()
        export_png(workspace / "large-annotated.png", photo, state, rectified=True)
        output = {
            "load_32mp_s": decode,
            "rectify_and_repaint_s": rectify,
            "rectified_png_s": perf_counter() - step,
        }
    output["peak_rss_mib"] = peak_rss_bytes() / 1024**2
    print(json.dumps(output))


def summarize(samples):
    return {
        key: {
            "median": median(sample[key] for sample in samples),
            "min": min(sample[key] for sample in samples),
            "max": max(sample[key] for sample in samples),
        }
        for key in samples[0]
    }


def make_fixture(workspace):
    from PIL import Image

    texture = Image.linear_gradient("L").rotate(90).resize((8000, 4000), Image.Resampling.BICUBIC)
    texture.convert("RGB").save(workspace / "large.tiff", compression="raw")


def host_info():
    result = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "logical_cpus_visible": os.cpu_count(),
        "qt_platform": "offscreen",
        "requested_opencv_blas_threads": 1,
    }
    if sys.platform.startswith("linux"):
        strings = Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines()
        result["cpu_model"] = next(
            (line.split(":", 1)[1].strip() for line in strings if line.startswith("model name")), None
        )
        control = Path("/sys/fs/cgroup/memory.max")
        if control.exists():
            result["cgroup_memory_max"] = control.read_text(encoding="utf-8").strip()
        quota = Path("/sys/fs/cgroup/cpu.max")
        if quota.exists():
            result["cgroup_cpu_max"] = quota.read_text(encoding="utf-8").strip()
    return result


def main():
    started = perf_counter()
    parser = ArgumentParser(description="Benchmark Metric in fresh offscreen Qt processes.")
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--worker", choices=("startup", "sample", "large"))
    parser.add_argument("--workspace", type=Path)
    options = parser.parse_args()
    if options.worker:
        child(options.worker, options.workspace, started)
        return
    if options.runs < 1:
        parser.error("--runs must be positive")
    environment = dict(
        os.environ, QT_QPA_PLATFORM="offscreen", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"
    )
    report = {"host": host_info(), "runs_per_workload": options.runs, "workloads": {}}
    with TemporaryDirectory(prefix="metric-benchmark-") as directory:
        workspace = Path(directory)
        make_fixture(workspace)
        for mode in ("startup", "sample", "large"):
            samples = []
            for _ in range(options.runs):
                begin = perf_counter()
                process = subprocess.run(
                    [sys.executable, "-m", "scripts.benchmark", "--worker", mode, "--workspace", directory],
                    env=environment,
                    capture_output=True,
                    text=True,
                    timeout=90,
                    check=True,
                )
                sample = json.loads(process.stdout)
                if mode == "startup":
                    sample["parent_spawn_to_exit_s"] = perf_counter() - begin
                samples.append(sample)
            report["workloads"][mode] = {"summary": summarize(samples), "samples": samples}
    data = json.dumps(report, indent=2) + "\n"
    if options.json:
        options.json.parent.mkdir(parents=True, exist_ok=True)
        options.json.write_text(data, encoding="utf-8")
    print(data, end="")


if __name__ == "__main__":
    main()
