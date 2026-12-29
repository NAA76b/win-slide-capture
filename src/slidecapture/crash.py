"""Crash reports and a prefilled GitHub issue URL. Nothing is uploaded automatically."""
from __future__ import annotations

import faulthandler
import logging
import os
import platform
import sys
import threading
import traceback
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from types import TracebackType

from slidecapture.logging_setup import read_log_tail
from slidecapture.paths import crashes_dir, ensure_app_dirs
from slidecapture.version import APP_NAME, ISSUES_NEW, __version__

log = logging.getLogger(__name__)
_fault_file = None


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def crash_report_path(kind: str = "crash") -> Path:
    ensure_app_dirs()
    return crashes_dir() / f"{kind}-{_stamp()}.txt"


def write_crash_report(
    exc_type: type[BaseException] | None = None,
    exc: BaseException | None = None,
    tb: TracebackType | None = None,
    *,
    kind: str = "crash",
    extra: str = "",
) -> Path:
    path = crash_report_path(kind)
    lines = [
        f"{APP_NAME} crash report",
        f"version: {__version__}",
        f"os: {platform.platform()}",
        f"python: {sys.version}",
        f"executable: {sys.executable}",
        f"frozen: {getattr(sys, 'frozen', False)}",
        f"pid: {os.getpid()}",
        f"time_utc: {datetime.now(timezone.utc).isoformat()}",
        "",
    ]
    if extra:
        lines.extend([extra, ""])
    if exc_type is not None:
        lines.append("traceback:")
        lines.extend(traceback.format_exception(exc_type, exc, tb))
    else:
        lines.append("traceback: (none)")
    lines.extend(["", "recent log tail:", read_log_tail()])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def latest_crash() -> Path | None:
    folder = crashes_dir()
    if not folder.exists():
        return None
    reports = sorted(folder.glob("*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    return reports[0] if reports else None


def github_issue_url() -> str:
    crash = latest_crash()
    body_parts = [
        f"**Version:** {__version__}",
        f"**OS:** {platform.platform()}",
        "",
        "What happened?",
        "",
        "(please describe)",
        "",
    ]
    if crash is not None:
        body_parts.extend(
            [
                f"Latest local crash report: `{crash.name}`",
                "Please attach that file from `%LOCALAPPDATA%\\SlideCapture\\crashes` if you can.",
                "",
            ]
        )
        try:
            snippet = crash.read_text(encoding="utf-8", errors="replace")[:2500]
            body_parts.extend(["```", snippet, "```"])
        except Exception:
            pass
    else:
        tail = read_log_tail(2000)
        if tail:
            body_parts.extend(["Recent log tail:", "```", tail[-1500:], "```"])
    query = urllib.parse.urlencode(
        {
            "title": f"{APP_NAME} {__version__} problem",
            "body": "\n".join(body_parts),
        }
    )
    return f"{ISSUES_NEW}?{query}"


def _handle_exception(exc_type, exc, tb) -> None:
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc, tb)
        return
    try:
        path = write_crash_report(exc_type, exc, tb, kind="crash")
        log.critical("Unhandled exception; wrote %s", path, exc_info=(exc_type, exc, tb))
    except Exception:
        pass
    sys.__excepthook__(exc_type, exc, tb)


def _handle_thread_exception(args: threading.ExceptHookArgs) -> None:
    try:
        path = write_crash_report(args.exc_type, args.exc_value, args.exc_traceback, kind="thread")
        log.critical("Unhandled thread exception; wrote %s", path)
    except Exception:
        pass


def install_crash_hooks() -> None:
    global _fault_file
    ensure_app_dirs()
    sys.excepthook = _handle_exception
    threading.excepthook = _handle_thread_exception
    try:
        fault_path = crashes_dir() / "faulthandler.log"
        _fault_file = open(fault_path, "a", encoding="utf-8")
        faulthandler.enable(file=_fault_file, all_threads=True)
    except Exception:
        try:
            faulthandler.enable(all_threads=True)
        except Exception:
            pass
