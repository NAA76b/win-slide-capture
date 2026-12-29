"""Capture loop with Granola-style poll / motion sample / keepalive, plus self-heal."""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

from PIL import Image

from slidecapture.capture import CaptureTarget
from slidecapture.diff import compare, fingerprint, is_blank
from slidecapture.notes import CaptureSession

log = logging.getLogger(__name__)

POLL_S = 10.0
MOTION_WAIT_S = 1.0
MAX_BACKOFF_S = 60.0


class Runner:
    def __init__(
        self,
        target: CaptureTarget,
        session: CaptureSession,
        poll: float = POLL_S,
        on_status: Callable[[str], None] | None = None,
        on_saved: Callable[[int], None] | None = None,
    ):
        self.target = target
        self.session = session
        self.poll = max(10.0, float(poll or POLL_S))
        self.on_status = on_status
        self.on_saved = on_saved
        self.running = threading.Event()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._loop, name="capture-loop", daemon=True)
        self._errors = 0

    def start_thread(self) -> None:
        if not self.thread.is_alive():
            self.thread.start()

    def set_active(self, active: bool) -> None:
        if active:
            self.running.set()
            self._emit("Capturing")
            log.info("capture ON (%s)", self.target.label)
        else:
            self.running.clear()
            self._emit("Paused")
            log.info("capture OFF")

    def toggle(self) -> None:
        self.set_active(not self.running.is_set())

    def shutdown(self) -> None:
        self.running.clear()
        self.stop.set()

    def _emit(self, text: str) -> None:
        if self.on_status:
            try:
                self.on_status(text)
            except Exception:
                log.exception("status callback failed")

    def _loop(self) -> None:
        while not self.stop.is_set():
            if not self.running.wait(timeout=1.0):
                continue
            try:
                img = self.target.grab()
                if img is None:
                    raise RuntimeError("capture failed: target gone")
                status = self._step(img)
                log.info("poll: %s", status)
                self._errors = 0
                if status.startswith("saved-") and self.on_saved:
                    self.on_saved(self.session.count)
            except Exception as exc:
                self._errors += 1
                backoff = min(MAX_BACKOFF_S, 2 ** min(self._errors, 6))
                log.warning("poll error (%s); recovering in %.0fs", exc, backoff)
                self._emit(f"Recovering ({self._errors})")
                try:
                    self.target.resolve()
                except Exception:
                    log.exception("target resolve failed")
                self.stop.wait(backoff)
                continue
            self.stop.wait(self.poll)

    def _step(self, img: Image.Image) -> str:
        if self.session.prev_fp is None:
            return self.session.consider(img, None)
        fp = fingerprint(img)
        if is_blank(fp):
            return "blank"
        if not self.session.change_detection:
            return self.session.consider(img, None)
        raw = compare(self.session.prev_fp, fp, None, self.session.prev_size, img.size)
        motion = None
        if raw.changed:
            time.sleep(MOTION_WAIT_S)
            try:
                motion = self.target.grab()
            except Exception:
                log.exception("motion sample failed")
                motion = None
        return self.session.consider(img, motion)
