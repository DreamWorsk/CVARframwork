"""AR Studio entry.

Default: PySide6 editor.
Legacy Tkinter: python main.py --legacy
Player CLI is unchanged: python player.py <route.yaml>
"""

from __future__ import annotations

import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="AR Studio")
    parser.add_argument(
        "--legacy",
        action="store_true",
        help="Open the previous Tkinter editor",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Open the editor, load the demo route and exit",
    )
    parser.add_argument(
        "--preview-self-test",
        action="store_true",
        help="Start Qt Preview on the still frame, require a picture, then exit",
    )
    parser.add_argument(
        "--preview-self-test-out",
        default="",
        help="Write the Preview self-test frame to this PNG",
    )
    args = parser.parse_args()
    if args.legacy:
        from editor_tk import main as legacy_main

        legacy_main()
        return
    from editor.app import main as qt_main

    qt_main()


if __name__ == "__main__":
    main()
