import csv
from io import StringIO

from metric.geometry import UNITS, GeometryError, measure
from metric.session import atomic_write

FIELDS = ("id", "name", "type", "value", "unit", "perimeter", "perimeter_unit", "status")


def spreadsheet_text(value):
    clean = value.lstrip()
    return "'" + value if clean.startswith(("=", "+", "-", "@")) else value


def export_csv(path, state):
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS)
    writer.writeheader()
    scale = UNITS[state.unit]
    for annotation in state.annotations:
        row = {"id": annotation.id, "name": spreadsheet_text(annotation.name), "type": annotation.kind}
        try:
            result = measure(state.calibration, annotation.kind, annotation.points)
        except GeometryError as exc:
            row["status"] = f"invalid: {exc}"
        else:
            power = 2 if annotation.kind == "polygon" else 1
            row["value"] = format(
                result.value / scale**power if annotation.kind != "angle" else result.value, ".15g"
            )
            row["unit"] = {"angle": "deg", "polygon": f"{state.unit}^2"}.get(annotation.kind, state.unit)
            if result.perimeter is not None:
                row["perimeter"] = format(result.perimeter / scale, ".15g")
                row["perimeter_unit"] = state.unit
            row["status"] = "outside_reference" if result.outside else "ok"
        writer.writerow(row)
    data = output.getvalue().encode("utf-8-sig")
    atomic_write(path, lambda stream: stream.write(data))
