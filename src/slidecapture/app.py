"""Tray application: start/stop capture, notes, settings, updates, crash reporting."""
from __future__ import annotations

import logging
import os
import queue
import sys
import threading
import time
import webbrowser
from pathlib import Path

from PIL import Image, ImageDraw

from slidecapture.autostart import set_start_with_windows
from slidecapture.capture import CaptureTarget
from slidecapture.commands import CommandWatcher, smoke_mode
from slidecapture.crash import github_issue_url, install_crash_hooks
from slidecapture.instance import acquire_app_lock
from slidecapture.logging_setup import setup_logging
from slidecapture.notes import (
    CaptureSession,
    SessionIndex,
    default_session_title,
    now_local,
    unique_session_dir,
)
from slidecapture.paste import paste_image_into_notes
from slidecapture.quiet import lower_process_priority
from slidecapture.paths import (
    crashes_dir,
    ensure_app_dirs,
    logs_dir,
    quit_flag_path,
    update_flag_path,
)
from slidecapture.runner import Runner
from slidecapture.settings import load_settings, notes_dir_from, save_settings
from slidecapture.ui import (
    control_panel,
    first_run_dialog,
    open_path,
    picker_dialog,
    sessions_dialog,
    show_error,
    show_info,
)
from slidecapture.updater import UPDATE_EXIT, check_for_update, download_and_verify, launch_silent_installer
from slidecapture.version import APP_NAME, __version__
from slidecapture.wispr import notetaker_status

log = logging.getLogger(__name__)

DAY_S = 24 * 60 * 60


def make_icon_image(active: bool = False) -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    color = (40, 160, 80, 255) if active else (30, 110, 200, 255)
    draw.rounded_rectangle((4, 4, 60, 60), radius=12, fill=color)
    draw.rectangle((14, 20, 50, 44), fill=(255, 255, 255, 255))
    return img


def already_running_notice() -> None:
    if sys.platform == "win32":
        try:
            import ctypes

            if not smoke_mode():
                # MB_OK only: no icon flag, so Windows does not play a ding.
                ctypes.windll.user32.MessageBoxW(
                    0,
                    "Slide Capture is already running. Look for the icon near the clock.",
                    APP_NAME,
                    0x0,
                )
            return
        except Exception:
            pass
    print("Slide Capture is already running.", flush=True)


class SlideCaptureApp:
    def __init__(self) -> None:
        self.settings = load_settings()
        self.index = SessionIndex()
        self.icon = None
        self.hotkeys = None
        self.runner: Runner | None = None
        self.session: CaptureSession | None = None
        self.session_id: int | None = None
        self.target: CaptureTarget | None = None
        self.status = "Paused"
        self._ui_queue: queue.Queue = queue.Queue()
        self._stop_update = threading.Event()
        self._stop_wispr = threading.Event()
        self._capture_lock = threading.Lock()
        self._wispr_started = False
        self._wispr_suppressed_id = ""
        self._pending_session_title = ""
        self._ui_thread = threading.Thread(target=self._ui_loop, name="ui", daemon=True)
        self._ui_thread.start()
        self.commands = CommandWatcher(self)
        self.start_capture_on_launch = False

    def _ui_loop(self) -> None:
        while True:
            fn = self._ui_queue.get()
            if fn is None:
                return
            try:
                fn()
            except Exception:
                log.exception("UI action failed")

    def tooltip(self) -> str:
        state = "capturing" if self.runner and self.runner.running.is_set() else "paused"
        return f"{APP_NAME} {__version__} — {state}"

    def set_status(self, text: str) -> None:
        self.status = text
        if self.icon is not None:
            try:
                active = bool(self.runner and self.runner.running.is_set())
                self.icon.icon = make_icon_image(active)
                self.icon.title = self.tooltip()
            except Exception:
                log.exception("Could not update tray icon")

    def notify(self, message: str) -> None:
        log.info(message)
        if self.settings.get("quiet_notifications", True):
            return
        if self.icon is not None:
            try:
                self.icon.notify(message, APP_NAME)
            except Exception:
                pass

    def _run_ui(self, fn) -> None:
        self._ui_queue.put(fn)

    def start_capture(self) -> None:
        with self._capture_lock:
            self._start_capture_locked()

    def _start_capture_locked(self) -> None:
        if self.runner and self.runner.running.is_set():
            return
        if self.session is None:
            self._begin_session()
        assert self.runner is not None
        self.runner.set_active(True)
        self.set_status("Capturing")
        self.notify("Capturing. Press Ctrl+Alt+S to stop.")

    def stop_capture(self) -> None:
        with self._capture_lock:
            self._stop_capture_locked()

    def _stop_capture_locked(self) -> None:
        if self.runner:
            self.runner.set_active(False)
        self.set_status("Paused")
        self.notify("Capture paused.")

    def stop_from_user(self) -> None:
        self.stop_capture()
        self._suppress_current_wispr_meeting()

    def toggle_capture(self) -> None:
        if self.runner and self.runner.running.is_set():
            self.stop_from_user()
        else:
            self._wispr_suppressed_id = ""
            self.start_capture()

    def _suppress_current_wispr_meeting(self) -> None:
        try:
            status = notetaker_status()
        except Exception:
            return
        if status.active and status.meeting_id:
            self._wispr_suppressed_id = status.meeting_id
            self._wispr_started = False

    def _begin_session(self) -> None:
        notes_root = notes_dir_from(self.settings)
        title = self._pending_session_title or default_session_title()
        self._pending_session_title = ""
        folder = unique_session_dir(notes_root, title)
        folder.mkdir(parents=True, exist_ok=True)
        self.session = CaptureSession(
            folder,
            keepalive=bool(self.settings.get("keepalive")),
            title=title,
            change_detection=bool(self.settings.get("change_detection", True)),
            on_saved_image=self._after_save,
        )
        started = now_local().strftime("%Y-%m-%d %H:%M:%S")
        self.session_id = self.index.add(title, folder, started)
        self.target = CaptureTarget(
            mode=str(self.settings.get("capture_mode") or "monitor"),
            monitor=int(self.settings.get("monitor") or 1),
            window_title=str(self.settings.get("window_title") or ""),
        )
        if self.runner:
            self.runner.shutdown()
        self.runner = Runner(
            self.target,
            self.session,
            poll=float(self.settings.get("poll_seconds") or 10),
            on_status=self.set_status,
            on_saved=self._on_saved,
        )
        self.runner.start_thread()
        log.info("Session started: %s", folder)

    def _on_saved(self, count: int) -> None:
        if self.session_id is not None:
            self.index.update_count(self.session_id, count)

    def _after_save(self, image, path) -> None:
        if smoke_mode() or not self.settings.get("paste_into_notes", True):
            return
        hint = str(self.settings.get("paste_target_hint") or "").strip()
        extra = [hint] if hint else None
        snapshot = image.copy()
        result = paste_image_into_notes(snapshot, extra)
        log.info("paste result: %s (%s)", result, path)

    def open_control_panel(self) -> None:
        capturing = bool(self.runner and self.runner.running.is_set())
        status = "Capturing" if capturing else "Paused"
        control_panel(
            settings=self.settings,
            sessions=self.index,
            status_text=status,
            capturing=capturing,
            on_save=self.apply_settings,
            on_start=self.start_capture,
            on_stop=self.stop_from_user,
        )

    def _end_session(self) -> None:
        with self._capture_lock:
            self._end_session_locked()

    def _end_session_locked(self) -> None:
        if self.runner:
            self.runner.shutdown()
        if self.session:
            self.session.finish()
            if self.session_id is not None:
                ended = now_local().strftime("%Y-%m-%d %H:%M:%S")
                self.index.finish(self.session_id, ended, self.session.count)
        self.runner = None
        self.session = None
        self.session_id = None

    def apply_settings(self, updated: dict) -> None:
        capturing = bool(self.runner and self.runner.running.is_set())
        if capturing:
            self._end_session()
        self.settings = updated
        save_settings(self.settings)
        try:
            set_start_with_windows(bool(self.settings.get("start_with_windows")))
        except Exception:
            log.exception("Could not update Start with Windows")
        if capturing:
            self.start_capture()
        self.notify("Settings saved.")

    def _wispr_loop(self) -> None:
        while not self._stop_wispr.wait(2.0):
            if smoke_mode() or not self.settings.get("follow_wispr_flow", True):
                continue
            try:
                self._sync_wispr_capture()
            except Exception:
                log.exception("Wispr Flow follow check failed")

    def _sync_wispr_capture(self) -> None:
        status = notetaker_status()
        capturing = bool(self.runner and self.runner.running.is_set())
        if status.active:
            if status.meeting_id and status.meeting_id == self._wispr_suppressed_id:
                return
            if capturing:
                return
            title = status.title.strip()
            self._pending_session_title = f"{title} Capture" if title else ""
            self.start_capture()
            self._wispr_started = True
            log.info("Started capture because Wispr Flow is taking notes (%s)", status.meeting_id or status.reason)
            return
        self._wispr_suppressed_id = ""
        if self._wispr_started:
            if capturing:
                self.stop_capture()
            self._end_session()
            self._wispr_started = False
            log.info("Stopped capture because Wispr Flow note taking ended")

    def open_notes(self) -> None:
        if self.session:
            open_path(self.session.out_dir)
        else:
            open_path(notes_dir_from(self.settings))

    def open_logs(self) -> None:
        open_path(logs_dir())

    def open_crashes(self) -> None:
        open_path(crashes_dir())

    def report_problem(self) -> None:
        webbrowser.open(github_issue_url())

    def check_updates(self, silent_if_current: bool = False) -> None:
        try:
            info = check_for_update(__version__)
        except Exception as exc:
            log.exception("Update check failed")
            if not silent_if_current:
                show_error(APP_NAME, f"Could not check for updates.\n{exc}")
            return
        if info is None:
            if not silent_if_current:
                show_info(APP_NAME, f"You already have the latest version ({__version__}).")
            return
        self.notify(f"Downloading update {info.tag}…")
        try:
            installer = download_and_verify(info)
            launch_silent_installer(installer)
        except Exception as exc:
            log.exception("Update failed")
            show_error(APP_NAME, f"Update failed.\n{exc}")
            return
        self.quit(update=True)

    def _update_loop(self) -> None:
        # Startup check shortly after launch, then daily.
        if self._stop_update.wait(8):
            return
        while not self._stop_update.is_set():
            self.settings = load_settings()
            if self.settings.get("auto_update"):
                last = float(self.settings.get("last_update_check") or 0)
                due = (time.time() - last) >= DAY_S or last == 0
                if due:
                    try:
                        info = check_for_update(__version__)
                        self.settings["last_update_check"] = time.time()
                        save_settings(self.settings)
                        if info is not None:
                            installer = download_and_verify(info)
                            launch_silent_installer(installer)
                            self.quit(update=True)
                            return
                    except Exception:
                        log.exception("Background update check failed")
            if self._stop_update.wait(DAY_S):
                return

    def start_hotkeys(self) -> None:
        try:
            from pynput import keyboard

            combo = self.settings.get("hotkey") or "<ctrl>+<alt>+s"
            self.hotkeys = keyboard.GlobalHotKeys({combo: self.toggle_capture})
            self.hotkeys.start()
            log.info("Hotkey registered: %s", combo)
        except Exception:
            log.exception("Hotkey unavailable; use the tray menu")

    def quit(self, update: bool = False) -> None:
        log.info("Quitting (update=%s)", update)
        self._stop_update.set()
        self._stop_wispr.set()
        self._ui_queue.put(None)
        if getattr(self, "commands", None) is not None:
            self.commands.shutdown()
        self._end_session()
        if self.hotkeys is not None:
            try:
                self.hotkeys.stop()
            except Exception:
                pass
        try:
            if update:
                update_flag_path().write_text("1", encoding="utf-8")
            else:
                quit_flag_path().write_text("1", encoding="utf-8")
        except Exception:
            pass
        if self.icon is not None:
            try:
                self.icon.stop()
            except Exception:
                pass
        if update:
            os._exit(UPDATE_EXIT)

    def run_tray(self) -> None:
        import pystray
        from pystray import MenuItem as Item

        def on_start(icon, item):
            self.start_capture()

        def on_stop(icon, item):
            self.stop_from_user()

        def on_toggle(icon, item):
            self.toggle_capture()

        menu = pystray.Menu(
            Item("Start", on_start, default=True),
            Item("Stop", on_stop),
            Item("Start / stop", on_toggle),
            pystray.Menu.SEPARATOR,
            Item("Open Slide Capture", lambda i, it: self._run_ui(self.open_control_panel), default=False),
            Item("Choose monitor or window…", lambda i, it: self._run_ui(lambda: picker_dialog(self.settings, self.apply_settings))),
            Item("Open notes", lambda i, it: self.open_notes()),
            Item("Sessions…", lambda i, it: self._run_ui(lambda: sessions_dialog(self.index))),
            Item("Settings…", lambda i, it: self._run_ui(self.open_control_panel)),
            pystray.Menu.SEPARATOR,
            Item("Open logs", lambda i, it: self.open_logs()),
            Item("Report a problem", lambda i, it: self.report_problem()),
            Item("Check for updates", lambda i, it: self._run_ui(lambda: self.check_updates(False))),
            pystray.Menu.SEPARATOR,
            Item("Quit", lambda i, it: self.quit(False)),
        )
        self.icon = pystray.Icon("slide-capture", make_icon_image(False), self.tooltip(), menu)
        self.icon.run()

    def run(self) -> int:
        self.start_hotkeys()
        self.commands.start()
        threading.Thread(target=self._update_loop, name="updater", daemon=True).start()
        threading.Thread(target=self._wispr_loop, name="wispr-follow", daemon=True).start()
        if self.start_capture_on_launch:
            self.start_capture()
        if not smoke_mode() and self.settings.get("show_control_panel", True):
            self._run_ui(self.open_control_panel)
        elif not self.settings.get("first_run_done") and not smoke_mode():
            self.settings["first_run_done"] = True
            save_settings(self.settings)
            self._run_ui(first_run_dialog)
        if not self.settings.get("first_run_done"):
            self.settings["first_run_done"] = True
            save_settings(self.settings)
        try:
            self.run_tray()
        except Exception:
            log.exception("Tray unavailable; running without an icon")
            try:
                while True:
                    time.sleep(0.4)
            except KeyboardInterrupt:
                self.quit(False)
        return 0


def run_app(start_capture: bool = False) -> int:
    ensure_app_dirs()
    setup_logging()
    lower_process_priority()
    install_crash_hooks()
    lock = acquire_app_lock()
    if lock is None:
        already_running_notice()
        return 0
    log.info("%s %s starting", APP_NAME, __version__)
    try:
        update_flag_path().unlink(missing_ok=True)
    except Exception:
        pass
    app = SlideCaptureApp()
    app.start_capture_on_launch = start_capture
    return app.run()
