import argparse
import sys

from detectors.marker_detector import MarkerDetector
from framework.i18n import load_settings, set_language, t
from framework.pipeline import ARPipeline
from framework.route import load_route, resolve_route_file
from renderers.excursion_renderer import ExcursionRenderer
from sources.camera import CameraSource
from sources.image_source import ImageSource
from sources.ip_camera import IPCameraSource


def build_source(args):
    if args.image:
        return ImageSource(args.image, width=1280, height=720)
    if args.ip:
        return IPCameraSource(args.ip, width=1280, height=720)
    source = CameraSource(device_id=args.camera, width=1280, height=720)
    source._ensure_opened()
    return source


def main():
    load_settings()
    parser = argparse.ArgumentParser(description=t("player.desc"))
    parser.add_argument("route", help=t("player.help"))
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--ip", default="")
    parser.add_argument("--image", default="")
    parser.add_argument("--lang", choices=("ru", "en"), default="")
    args = parser.parse_args()
    if args.lang:
        set_language(args.lang, persist=False)

    route_file = str(resolve_route_file(args.route))
    route = load_route(route_file)
    try:
        source = build_source(args)
    except Exception as error:
        print(t("player.source_fail", error=error))
        sys.exit(1)

    detector = MarkerDetector(route_file)
    renderer = ExcursionRenderer(route_file, width=1280, height=720)
    print(t("player.route", title=route["title"]))
    ARPipeline(source, detector, renderer).run()


if __name__ == "__main__":
    main()
