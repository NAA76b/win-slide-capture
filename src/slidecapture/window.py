"""Main Slide Capture window: start, stop, and see where slides are going."""
from __future__ import annotations

import logging
import sys
import tkinter as tk
import tkinter.font as tkfont
from typing import Callable

from PIL import Image, ImageDraw, ImageTk

from slidecapture.flow_note import live_meeting
from slidecapture.styles import STYLE_IDS, STYLES, build, style_title
from slidecapture.version import APP_NAME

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
        return cleaned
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
    def __init__(self, app, style: str | None = None):
        _dpi()
        self.app = app
        chosen = style or (app.settings or {}).get("ui_style") or "affectui"
        self.style_id = chosen if chosen in STYLE_IDS else "affectui"
        self.root = tk.Tk()
        self.root.title(APP_NAME)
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
        self.style_colors = {"ready": "#111111", "capturing": "#166534", "recovering": "#a16207", "width": 500}
        self.motion = False
        self.recolor_status = True

        self._build()
        self.refresh()
        self.root.after(700, self._tick)

    def _build(self) -> None:
        self._fact_labels = {}
        self.motion = False
        self.detail_label = None
        self.count_label = None
        self.recolor_status = self.style_id not in {"inspora", "horizonx", "bencho"}
        build(self, self.style_id)
        self.root.title(f"{APP_NAME} · {style_title(self.style_id)}")
        self._fit_window()
        self.root.after_idle(self._fit_window)

    def set_style(self, style_id: str) -> None:
        if style_id not in STYLE_IDS:
            return
        self.style_id = style_id
        settings = getattr(self.app, "settings", None)
        if isinstance(settings, dict):
            settings["ui_style"] = style_id
            if "hotkey" in settings:
                try:
                    from slidecapture.settings import save_settings

                    save_settings(settings)
                except Exception:
                    log.exception("Could not save the selected style")
        for child in self.root.winfo_children():
            child.destroy()
        self._fitted_height = None
        self._build()
        self.refresh()

    def _styles(self) -> None:
        dialog = tk.Toplevel(self.root)
        dialog.title("Slide Capture styles")
        dialog.configure(bg="#ffffff")
        dialog.transient(self.root)
        dialog.resizable(False, False)
        tk.Label(dialog, text="Choose a style", bg="#ffffff", fg="#111111", font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(dialog, text="Each window follows one site's layout, type, and controls.", bg="#ffffff", fg="#666666", font=("Segoe UI", 9)).pack(anchor="w", padx=16)
        for style_id, title, principle in STYLES:
            row = tk.Frame(dialog, bg="#ffffff")
            row.pack(fill="x", padx=16, pady=4)
            tk.Button(
                row,
                text=title,
                command=lambda chosen=style_id: self._choose_style(dialog, chosen),
                bg="#111111" if style_id == self.style_id else "#f4f4f5",
                fg="white" if style_id == self.style_id else "#111111",
                relief="flat",
                font=("Segoe UI", 10, "bold"),
                width=12,
                anchor="w",
                padx=8,
            ).pack(side="left")
            tk.Label(row, text=principle, bg="#ffffff", fg="#444444", font=("Segoe UI", 9)).pack(side="left", padx=8)
        tk.Button(dialog, text="Close", command=dialog.destroy, relief="flat", bg="#f4f4f5", font=("Segoe UI", 9)).pack(anchor="e", padx=16, pady=12)
        dialog.grab_set()

    def _choose_style(self, dialog: tk.Toplevel, style_id: str) -> None:
        dialog.destroy()
        self.set_style(style_id)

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
        previous = self.status_var.get()
        if recovering:
            self.status_var.set(self.app.status)
            self.status_detail_var.set("Capture paused while Slide Capture recovers.")
            color = self.style_colors["recovering"]
        elif capturing:
            self.status_var.set("Capturing")
            self.status_detail_var.set("Watching the shared screen. A new slide is saved once.")
            color = self.style_colors["capturing"]
        else:
            self.status_var.set("Ready")
            self.status_detail_var.set("Press Start when the share begins.")
            color = self.style_colors["ready"]

        if self.recolor_status and getattr(self, "status_label", None) is not None:
            try:
                self.status_label.configure(fg=color)
            except tk.TclError:
                pass

        if self.motion and previous != self.status_var.get() and getattr(self, "status_label", None) is not None:
            self._pulse_status()

        wanted = "danger" if capturing else "primary"
        label = "Stop capturing" if capturing else "Start capturing"
        if self.action_btn.cget("text") != label:
            self.action_btn.configure(text=label)
        if getattr(self.action_btn, "kind", None) != wanted:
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
        previous_count = self.count_var.get()
        self.count_var.set(str(count))
        if self.motion and previous_count != str(count) and getattr(self, "count_label", None) is not None:
            self._pulse_count()
        elif self.motion and previous != self.status_var.get():
            self._swap_detail()
        self._set_fact(self.action_var, getattr(self.app, "last_action", "") or self.app.status)
        self._fit_window()

    def _pulse_status(self) -> None:
        label = self.status_label
        label.configure(fg="#a3a3a3")
        self.root.after(150, lambda: label.configure(fg=self.style_colors["capturing"] if self.status_var.get() == "Capturing" else self.style_colors["ready"]))

    def _pulse_count(self) -> None:
        label = self.count_label
        face = label.cget("font")
        label.configure(fg="#a3a3a3", font=("Segoe UI", 22, "bold"))
        self.root.after(90, lambda: label.configure(fg="#171717", font=face))

    def _swap_detail(self) -> None:
        label = getattr(self, "detail_label", None)
        if label is None:
            return
        label.configure(fg="#d4d4d4")
        self.root.after(120, lambda: label.configure(fg="#737373"))

    def _set_fact(self, variable: tk.StringVar, text: str) -> None:
        label = self._fact_labels.get(id(variable))
        variable.set(_fit_label(label, text) if label is not None else _one_line(text))
        self._fit_window()

    def _fit_window(self) -> None:
        self.root.update_idletasks()
        width = int(self.style_colors.get("width") or 500)
        needed = min(self.root.winfo_reqheight() + 8, 700)
        if getattr(self, "_fitted_height", None) == needed and getattr(self, "_fitted_width", None) == width:
            return
        self._fitted_height = needed
        self._fitted_width = width
        if getattr(self, "_placed", False):
            x = self.root.winfo_x()
            y = self.root.winfo_y()
        else:
            x, y = 36, 4
            self._placed = True
        self.root.geometry(f"{width}x{needed}+{x}+{y}")
        self.root.minsize(min(width, 480), min(needed, 640))

    def run(self) -> None:
        self.root.mainloop()
