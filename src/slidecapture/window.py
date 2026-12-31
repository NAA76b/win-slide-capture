"""Main Slide Capture window: start, stop, and see where slides are going."""
from __future__ import annotations

import logging
import sys
import tkinter as tk
import tkinter.font as tkfont
from typing import Callable

from PIL import Image, ImageDraw, ImageTk

from slidecapture.flow_note import live_meeting
from slidecapture.theme import (
    ACCENT,
    GROUND,
    INK,
    LINE,
    OK,
    SECONDARY,
    SURFACE,
    TERTIARY,
    WARN,
    ActionButton,
    font,
)
from slidecapture.version import APP_NAME, __version__

log = logging.getLogger(__name__)


def _dpi() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def _one_line(text: str, limit: int = 72) -> str:
    cleaned = " ".join(str(text).split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip() + "…"


def _fit_label(label: tk.Label, text: str) -> str:
    cleaned = " ".join(str(text).split())
    width = label.winfo_width()
    if width <= 1:
        return _one_line(cleaned)
    face = tkfont.Font(font=label.cget("font"))
    if face.measure(cleaned) <= width - 4:
        return cleaned
    ellipsis = "…"
    while cleaned and face.measure(cleaned + ellipsis) > width - 4:
        cleaned = cleaned[:-1]
    return cleaned.rstrip(" -|") + ellipsis


def _icon_image(active: bool = False) -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    color = (6, 118, 71, 255) if active else (29, 78, 216, 255)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=color)
    draw.rounded_rectangle((16, 20, 48, 44), radius=3, fill=(255, 255, 255, 255))
    return img


class ControlWindow:
    def __init__(self, app):
        _dpi()
        self.app = app
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg=GROUND)
        self.root.geometry("520x640+48+28")
        self.root.minsize(480, 600)
        self.root.protocol("WM_DELETE_WINDOW", self.hide)
        self._photo = ImageTk.PhotoImage(_icon_image(False))
        self.root.iconphoto(True, self._photo)

        self.status_var = tk.StringVar(value="Ready")
        self.status_detail_var = tk.StringVar(value="Press Start when the share begins.")
        self.flow_var = tk.StringVar(value="Checking Wispr Flow…")
        self.target_var = tk.StringVar(value="Starts when you press Start")
        self.count_var = tk.StringVar(value="0")
        self.action_var = tk.StringVar(value="Waiting to start")
        self._fact_labels: dict[int, tk.Label] = {}

        self._build()
        self.refresh()
        self.root.after(700, self._tick)

    def _build(self) -> None:
        pad = tk.Frame(self.root, bg=GROUND)
        pad.pack(fill="both", expand=True, padx=22, pady=12)

        header = tk.Frame(pad, bg=GROUND)
        header.pack(fill="x")
        title_row = tk.Frame(header, bg=GROUND)
        title_row.pack(fill="x")
        tk.Label(title_row, text=APP_NAME, bg=GROUND, fg=INK, font=font(20, "bold")).pack(side="left")
        tk.Label(title_row, text=__version__, bg=GROUND, fg=TERTIARY, font=font(9)).pack(side="right", pady=(8, 0))
        tk.Label(
            header,
            text="Saves each new shared slide and pastes it into your Wispr Flow note.",
            bg=GROUND,
            fg=SECONDARY,
            font=font(10),
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        status = tk.Frame(pad, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
        status.pack(fill="x", pady=(8, 0))
        status_inner = tk.Frame(status, bg=SURFACE)
        status_inner.pack(fill="x", padx=16, pady=10)

        top = tk.Frame(status_inner, bg=SURFACE)
        top.pack(fill="x")
        self.status_label = tk.Label(top, textvariable=self.status_var, bg=SURFACE, fg=INK, font=font(18, "bold"))
        self.status_label.pack(side="left")
        count_box = tk.Frame(top, bg=SURFACE)
        count_box.pack(side="right")
        tk.Label(count_box, text="SLIDES SAVED", bg=SURFACE, fg=TERTIARY, font=font(8, "bold")).pack(anchor="e")
        tk.Label(count_box, textvariable=self.count_var, bg=SURFACE, fg=INK, font=font(18, "bold")).pack(anchor="e")

        tk.Label(
            status_inner,
            textvariable=self.status_detail_var,
            bg=SURFACE,
            fg=SECONDARY,
            font=font(10),
            wraplength=440,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(8, 0))
        tk.Label(
            status_inner,
            text="Ctrl+Alt+S also starts and stops capture.",
            bg=SURFACE,
            fg=TERTIARY,
            font=font(9),
        ).pack(anchor="w", pady=(4, 0))

        facts = tk.Frame(pad, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
        facts.pack(fill="x", pady=(8, 0))
        fact_inner = tk.Frame(facts, bg=SURFACE)
        fact_inner.pack(fill="x", padx=18, pady=4)
        self._fact(fact_inner, "Wispr Flow", self.flow_var)
        self._rule(fact_inner)
        self._fact(fact_inner, "Capturing", self.target_var)
        self._rule(fact_inner)
        self._fact(fact_inner, "Last action", self.action_var)

        steps = tk.Frame(pad, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
        steps.pack(fill="x", pady=(8, 0))
        step_inner = tk.Frame(steps, bg=SURFACE)
        step_inner.pack(fill="x", padx=16, pady=10)
        tk.Label(step_inner, text="Before you start", bg=SURFACE, fg=INK, font=font(12, "bold")).pack(anchor="w")
        for number, line in (
            ("1", "Open the Wispr Flow meeting note and stay on My thoughts."),
            ("2", "Join the Teams, Zoom, or Meet call."),
            ("3", "Press Start when the share begins."),
        ):
            row = tk.Frame(step_inner, bg=SURFACE)
            row.pack(fill="x", pady=(6, 0))
            tk.Label(row, text=number, bg=SURFACE, fg=ACCENT, font=font(10, "bold"), width=2, anchor="w").pack(side="left")
            tk.Label(row, text=line, bg=SURFACE, fg=INK, font=font(10), anchor="w", justify="left", wraplength=400).pack(
                side="left", fill="x", expand=True
            )

        self.action_btn = ActionButton(pad, "Start capturing", self._toggle, kind="primary")
        self.action_btn.pack(fill="x", pady=(10, 8))

        row = tk.Frame(pad, bg=GROUND)
        row.pack(fill="x")
        for text, command in (
            ("Open notes", self.app.open_notes),
            ("Sessions", self._sessions),
            ("Settings", self._settings),
            ("Quit", lambda: self.app.quit(False)),
        ):
            ActionButton(row, text, command, kind="quiet").pack(side="left", padx=(0, 8))

        tk.Label(
            pad,
            text="Closing this window leaves Slide Capture in the tray.",
            bg=GROUND,
            fg=TERTIARY,
            font=font(9),
        ).pack(anchor="w", pady=(8, 4))

        self._fit_window()

    def _fact(self, parent: tk.Frame, label: str, variable: tk.StringVar) -> None:
        block = tk.Frame(parent, bg=SURFACE)
        block.pack(fill="x", pady=3)
        tk.Label(block, text=label.upper(), bg=SURFACE, fg=TERTIARY, font=font(8, "bold")).pack(anchor="w")
        value = tk.Label(
            block,
            textvariable=variable,
            bg=SURFACE,
            fg=INK,
            font=font(10),
            anchor="w",
            justify="left",
        )
        value.pack(fill="x", pady=(2, 0))
        self._fact_labels[id(variable)] = value

    def _rule(self, parent: tk.Frame) -> None:
        tk.Frame(parent, bg=LINE, height=1).pack(fill="x")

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
            self.status_detail_var.set("Capture paused while Slide Capture recovers.")
            self.status_label.configure(fg=WARN)
        elif capturing:
            self.status_var.set("Capturing")
            self.status_detail_var.set("Watching the shared screen. A new slide is saved once.")
            self.status_label.configure(fg=OK)
        else:
            self.status_var.set("Ready")
            self.status_detail_var.set("Press Start when the share begins.")
            self.status_label.configure(fg=INK)

        wanted = "danger" if capturing else "primary"
        label = "Stop capturing" if capturing else "Start capturing"
        if self.action_btn.cget("text") != label:
            self.action_btn.configure(text=label)
        if self.action_btn.kind != wanted:
            self.action_btn.set_kind(wanted)

        self._photo = ImageTk.PhotoImage(_icon_image(capturing))
        self.root.iconphoto(True, self._photo)

        meeting = live_meeting()
        if meeting is None:
            flow = "No meeting note is recording. Slides still save to your notes folder."
        else:
            title = meeting[1].strip() or "Untitled meeting"
            if self.app.settings.get("paste_to_flow", True):
                flow = f'Note "{title}" is open. New slides paste there.'
            else:
                flow = f'Note "{title}" is open. Pasting is turned off in Settings.'
        self._set_fact(self.flow_var, flow)

        if self.app.target is not None and capturing:
            target = self.app.target.label or "Meeting window"
        elif capturing:
            target = "Looking for the meeting window"
        else:
            target = "Starts when you press Start"
        self._set_fact(self.target_var, target)

        count = self.app.session.count if self.app.session is not None else 0
        self.count_var.set(str(count))
        self._set_fact(self.action_var, getattr(self.app, "last_action", "") or self.app.status)

    def _set_fact(self, variable: tk.StringVar, text: str) -> None:
        label = self._fact_labels.get(id(variable))
        variable.set(_fit_label(label, text) if label is not None else _one_line(text))
        self._fit_window()

    def _fit_window(self) -> None:
        self.root.update_idletasks()
        needed = self.root.winfo_reqheight() + 6
        if getattr(self, "_fitted_height", None) == needed:
            return
        self._fitted_height = needed
        if getattr(self, "_placed", False):
            x = self.root.winfo_x()
            y = self.root.winfo_y()
        else:
            x, y = 40, 4
            self._placed = True
        self.root.geometry(f"520x{needed}+{x}+{y}")
        self.root.minsize(480, needed)

    def run(self) -> None:
        self.root.mainloop()
