from metric.geometry import calibrate
from metric.imaging import load_photo
from metric.session import Annotation, State
from metric.synthetic import INTERIOR_MM, PHOTO_REFERENCE, SAMPLE_IMAGE, synthetic_points


def sample_project():
    photo = load_photo(SAMPLE_IMAGE)
    calibration = calibrate("planar", PHOTO_REFERENCE, 100, 60)
    records = (
        ("polygon", "Pocket footprint", INTERIOR_MM),
        ("line", "Mounting pitch", ((26.7, 15.9), (73.3, 15.9))),
        ("angle", "Pocket corner", ((54, 40), (65, 40), (65, 28))),
    )
    annotations = tuple(
        Annotation(f"{index:032x}", kind, name, tuple(map(tuple, synthetic_points(points))))
        for index, (kind, name, points) in enumerate(records, 1)
    )
    return photo, State(calibration, annotations)
