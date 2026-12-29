"""Entry point. Default launch starts the watchdog; --app runs the tray process."""
from __future__ import annotations

import argparse
import sys

from slidecapture.logging_setup import setup_logging
from slidecapture.paths import ensure_app_dirs
from slidecapture.version import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Slide Capture")
    parser.add_argument("--app", action="store_true", help="Run the tray app (used by the watchdog)")
    parser.add_argument("--watchdog", action="store_true", help="Run the supervisor that restarts the app")
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    args = parser.parse_args(argv)

    if args.version:
        print(__version__)
        return 0

    ensure_app_dirs()
    setup_logging()

    if args.app:
        from slidecapture.app import run_app

        return run_app()

    from slidecapture.watchdog import run_watchdog

    return run_watchdog()


if __name__ == "__main__":
    sys.exit(main())
