"""Main Slide Capture window: start, stop, and see where slides are going."""
from __future__ import annotations

import logging
import sys
import tkinter as tk
from typing import Callable

from PIL import Image, ImageDraw, ImageTk

from slidecapture.flow_note import live_meeting
from slidecapture.version import APP_NAME, __version__

log = logging.getLogger(__name__)

BG = "#f3f5f7"
CARD = "#ffffff"
INK = "#1b2430"
MUTED = "#5c6b7a"
LINE = "#d5dde6"
GREEN = "#1f7a4d"
GREEN_DARK = "#17633e"
RED = "#b42318"
AMBER = "#9a6700"


def _dpi() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def _icon_image(active: bool = False) -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    color = (31, 122, 77, 255) if active else (30, 110, 200, 255)
    draw.rounded_rectangle((4, 4, 60, 60), radius=12, fill=color)
    draw.rectangle((14, 20, 50, 44), fill=(255, 255, 255, 255))
    return img


class ControlWindow:
    def __init__(self, app):
        _dpi()
        self.app = app
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg=BG)
        self.root.geometry("560x660+36+16")
        self.root.minsize(520, 640)
        self.root.protocol("WM_DELETE_WINDOW", self.hide)
        self._photo = ImageTk.PhotoImage(_icon_image(False))
        self.root.iconphoto(True, self._photo)

        self.status_var = tk.StringVar(value="Ready")
        self.flow_var = tk.StringVar(value="Checking Wispr Flow…")
        self.target_var = tk.StringVar(value="Starts when you press Start")
        self.count_var = tk.StringVar(value="0")
        self.action_var = tk.StringVar(value="Waiting to start")

        self._build()
        self.refresh()
        self.root.after(700, self._tick)

    def _build(self) -> None:
        pad = tk.Frame(self.root, bg=BG)
        pad.pack(fill="both", expand=True, padx=22, pady=14)

        tk.Label(pad, text=APP_NAME, bg=BG, fg=INK, font=("Segoe UI", 22, "bold")).pack(anchor="w")
        tk.Label(
            pad,
            text="Saves each new shared slide and pastes it into your Wispr Flow note.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 10),
            wraplength=500,
            justify="left",
        ).pack(anchor="w", pady=(2, 10))

        status = tk.Frame(pad, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        status.pack(fill="x")
        inner = tk.Frame(status, bg=CARD)
        inner.pack(fill="x", padx=16, pady=14)
        self.status_label = tk.Label(inner, textvariable=self.status_var, bg=CARD, fg=GREEN, font=("Segoe UI", 16, "bold"))
        self.status_label.pack(anchor="w")
        tk.Label(inner, text="Ctrl+Alt+S also starts and stops capture.", bg=CARD, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")

        steps = tk.Frame(pad, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        steps.pack(fill="x", pady=(12, 0))
        step_inner = tk.Frame(steps, bg=CARD)
        step_inner.pack(fill="x", padx=16, pady=14)
        tk.Label(step_inner, text="Before you start", bg=CARD, fg=INK, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        for line in (
            "1   Open the Wispr Flow meeting note and stay on My thoughts.",
            "2   Join the Teams, Zoom, or Meet call.",
            "3   Press Start when the share begins.",
        ):
            tk.Label(step_inner, text=line, bg=CARD, fg=INK, font=("Segoe UI", 10), anchor="w", justify="left").pack(
                anchor="w", pady=(6, 0)
            )

        facts = tk.Frame(pad, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        facts.pack(fill="x", pady=(12, 0))
        fact_inner = tk.Frame(facts, bg=CARD)
        fact_inner.pack(fill="x", padx=16, pady=12)
        self._fact(fact_inner, "Wispr Flow", self.flow_var)
        self._fact(fact_inner, "Capturing", self.target_var)
        self._fact(fact_inner, "Slides saved", self.count_var)
        self._fact(fact_inner, "Last action", self.action_var)

        self.action_btn = tk.Button(
            pad,
            text="Start capturing",
            command=self._toggle,
            bg=GREEN,
            fg="white",
            activebackground=GREEN_DARK,
            activeforeground="white",
            relief="flat",
            font=("Segoe UI", 13, "bold"),
            cursor="hand2",
            pady=10,
        )
        self.action_btn.pack(fill="x", pady=(12, 8))

        row = tk.Frame(pad, bg=BG)
        row.pack(fill="x")
        for text, command in (
            ("Open notes", self.app.open_notes),
            ("Sessions", self._sessions),
            ("Settings", self._settings),
            ("Quit", lambda: self.app.quit(False)),
        ):
            tk.Button(
                row,
                text=text,
                command=command,
                bg=CARD,
                fg=INK,
                relief="solid",
                bd=1,
                font=("Segoe UI", 9),
                cursor="hand2",
                padx=8,
                pady=4,
            ).pack(side="left", padx=(0, 8))

        tk.Label(
            pad,
            text="Closing this window leaves Slide Capture in the tray.",
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(8, 0))

    def _fact(self, parent: tk.Frame, label: str, variable: tk.StringVar) -> None:
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x", pady=3)
        tk.Label(row, text=label, bg=CARD, fg=MUTED, font=("Segoe UI", 9), width=14, anchor="w").pack(side="left")
        tk.Label(row, textvariable=variable, bg=CARD, fg=INK, font=("Segoe UI", 9), anchor="w", wraplength=340, justify="left").pack(
            side="left", fill="x", expand=True
        )

    def _toggle(self) -> None:
        self.app.toggle_capture()
        self.refresh()

    def _settings(self) -> None:
        from slidecapture.ui import settings_dialog

        settings_dialog(self.app.settings, self.app.apply_settings, parent=self.root)
        self.refresh()

    def _sessions(self) -> None:
        from slidecapture.ui import sessions_dialog

        sessions_dialog(self.app.index, parent=self.root)

    def call(self, fn: Callable) -> None:
        try:
            self.root.after(0, fn)
        except Exception:
            log.exception("Could not schedule UI action")

    def hide(self) -> None:
        self.root.withdraw()

    def show(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.update_idletasks()
        if sys.platform == "win32":
            try:
                import ctypes

                user32 = ctypes.windll.user32
                hwnd = int(self.root.winfo_id())
                parent = user32.GetParent(hwnd)
                target = parent or hwnd
                user32.ShowWindow(target, 9)
                user32.SetForegroundWindow(target)
            except Exception:
                log.exception("Could not focus the Slide Capture window")
        self.refresh()

    def close(self) -> None:
        try:
            self.root.after(0, self.root.destroy)
        except Exception:
            pass

    def _tick(self) -> None:
        self.refresh()
        try:
            self.root.after(700, self._tick)
        except Exception:
            return

    def refresh(self) -> None:
        capturing = bool(self.app.runner and self.app.runner.running.is_set())
        recovering = str(self.app.status).startswith("Recovering")
        if recovering:
            self.status_var.set(self.app.status)
            self.status_label.configure(fg=AMBER)
        elif capturing:
            self.status_var.set("Capturing")
            self.status_label.configure(fg=GREEN)
        else:
            self.status_var.set("Ready")
            self.status_label.configure(fg=INK)

        self.action_btn.configure(
            text="Stop capturing" if capturing else "Start capturing",
            bg=RED if capturing else GREEN,
            activebackground="#8f1d14" if capturing else GREEN_DARK,
        )
        self._photo = ImageTk.PhotoImage(_icon_image(capturing))
        self.root.iconphoto(True, self._photo)

        meeting = live_meeting()
        if meeting is None:
            self.flow_var.set("No meeting note is recording. Slides still save to your notes folder.")
        else:
            title = meeting[1].strip() or "Untitled meeting"
            if self.app.settings.get("paste_to_flow", True):
                self.flow_var.set(f'Note "{title}" is open. New slides paste there.')
            else:
                self.flow_var.set(f'Note "{title}" is open. Pasting is turned off in Settings.')

        if self.app.target is not None and capturing:
            self.target_var.set(self.app.target.label or "Meeting window")
        elif capturing:
            self.target_var.set("Looking for the meeting window")
        else:
            self.target_var.set("Starts when you press Start")

        count = self.app.session.count if self.app.session is not None else 0
        self.count_var.set(str(count))
        self.action_var.set(getattr(self.app, "last_action", "") or self.app.status)

    def run(self) -> None:
        self.root.mainloop()
