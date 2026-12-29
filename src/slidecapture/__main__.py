"""Entry point. Default launch starts the watchdog; --app runs the tray process."""
from __future__ import annotations

import argparse
import sys

from slidecapture.logging_setup import setup_logging
from slidecapture.paths import ensure_app_dirs, local_app_data
from slidecapture.version import __version__


def _write_cli_result(name: str, text: str) -> None:
    try:
        ensure_app_dirs()
        (local_app_data() / name).write_text(text + "\n", encoding="utf-8")
    except Exception:
        pass


def _check_update_cli() -> int:
    from slidecapture.updater import check_for_update, is_newer

    ensure_app_dirs()
    setup_logging()
    try:
        info = check_for_update(__version__)
    except Exception as exc:
        msg = f"error: {exc}"
        print(msg)
        _write_cli_result("update_check.txt", msg)
        return 1
    newer_probe = is_newer("v9.9.9", __version__)
    if info is None:
        msg = f"up to date {__version__}; newer-tag-probe={newer_probe}"
        print(msg)
        _write_cli_result("update_check.txt", msg)
        return 0
    msg = f"update available {info.tag}; newer-tag-probe={newer_probe}"
    print(msg)
    _write_cli_result("update_check.txt", msg)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Slide Capture")
    parser.add_argument("--app", action="store_true", help="Run the tray app (used by the watchdog)")
    parser.add_argument("--watchdog", action="store_true", help="Run the supervisor that restarts the app")
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    parser.add_argument("--check-update", action="store_true", help="Check GitHub Releases and write the result")
    parser.add_argument("--start-capture", action="store_true", help="Start capturing after launch (test hook)")
    args = parser.parse_args(argv)

    if args.version:
        print(__version__)
        _write_cli_result("version.txt", __version__)
        return 0

    if args.check_update:
        return _check_update_cli()

    ensure_app_dirs()
    setup_logging()

    if args.app:
        from slidecapture.app import run_app

        return run_app(start_capture=args.start_capture)

    from slidecapture.watchdog import run_watchdog

    return run_watchdog()


if __name__ == "__main__":
    sys.exit(main())
