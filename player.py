import argparse
import sys

from framework.applog import get_logger, install_excepthook, setup_logging
from framework.i18n import load_settings, set_language, t
from framework.paths import is_frozen, resolve_existing
from runtime.engine import create_runtime
from runtime.sinks import OpenCVWindowSink


def _attach_console() -> None:
    if sys.platform != "win32" or not is_frozen():
        return
    try:
        import ctypes

        ctypes.windll.kernel32.AllocConsole()
        sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace")
        sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace")
    except Exception:
        pass


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    setup_logging("player")
    install_excepthook("player")
    load_settings()
    parser = argparse.ArgumentParser(description=t("player.desc"))
    parser.add_argument("route", nargs="?", default="", help=t("player.help"))
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--ip", default="")
    parser.add_argument("--image", default="")
    parser.add_argument("--lang", choices=("ru", "en"), default="")
    parser.add_argument("--gui", action="store_true", help="Open the Qt Player window")
    parser.add_argument("--cli", action="store_true", help="Force the diagnostic CLI player")
    parser.add_argument("--self-test", action="store_true", help="Run Runtime once and exit")
    parser.add_argument("--self-test-out", default="", help="Write the self-test AR frame to this PNG")
    args = parser.parse_args(argv)
    if args.lang:
        set_language(args.lang, persist=False)

    wants_gui = args.gui or (not args.cli and not args.route and not args.self_test)
    if args.self_test:
        from player_gui import run_self_test

        route = str(resolve_existing(args.route)) if args.route else ""
        if not route:
            print("self-test requires a route")
            sys.exit(2)
        sys.exit(run_self_test(route, image=args.image, camera=args.camera, out=args.self_test_out))

    if wants_gui:
        from player_gui import main as gui_main

        gui_main(route=args.route, camera=args.camera, image=args.image, reload_settings=False)
        return

    _attach_console()
    route = str(resolve_existing(args.route))
    try:
        engine, loaded = create_runtime(
            route,
            camera=args.camera,
            image=args.image,
            ip=args.ip,
            owner="cli-player",
        )
    except Exception as error:
        get_logger().error("camera/runtime initialization failed: %s", error)
        print(t("player.source_fail", error=error))
        sys.exit(1)

    print(t("player.route", title=loaded["title"]))
    get_logger().info("cli runtime start route=%s", route)
    sink = OpenCVWindowSink(t("player.window"))
    sink.set_click_handler(engine.handle_click)
    engine.start()
    try:
        while engine.is_running():
            frame = engine.tick()
            if frame is None:
                if engine.last_error:
                    print(engine.last_error)
                    get_logger().error("runtime frame error: %s", engine.last_error)
                break
            if not sink.present(frame):
                break
    finally:
        engine.stop()
        sink.close()
        get_logger().info("cli runtime stop")


if __name__ == "__main__":
    main()
