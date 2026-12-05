from metric.geometry import calibrate
from metric.imaging import load_photo
from metric.sample import sample_project
from metric.session import Annotation, State, save_session
from metric.synthetic import generate_front_facing, generate_photo


def main():
    image = generate_photo()
    photo, state = sample_project()
    session = image.with_name("calibration-bench.metric.json")
    save_session(session, photo, state)
    print(image)
    print(session)

    front = generate_front_facing()
    front_photo = load_photo(front)
    calibration = calibrate("scale", [(100, 17), (900, 17)], 80)
    measurements = (
        Annotation("8e5272de65a94f2cbab9069ac64b4cde", "line", "Mounting pitch", ((267, 159), (733, 159))),
        Annotation(
            "4429128214724a428a3533611e4c40d6",
            "polygon",
            "Pocket footprint",
            ((350, 200), (650, 200), (650, 400), (350, 400)),
        ),
    )
    front_session = front.with_name("front-facing-bench.metric.json")
    save_session(front_session, front_photo, State(calibration, measurements))
    print(front)
    print(front_session)


if __name__ == "__main__":
    main()
