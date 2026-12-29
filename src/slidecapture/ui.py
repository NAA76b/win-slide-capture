"""Simple control panel and dialogs for a non-developer owner."""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Callable

from slidecapture.capture import list_monitors, list_windows
from slidecapture.notes import SessionIndex, SessionRecord
from slidecapture.settings import notes_dir_from

log = logging.getLogger(__name__)


def open_path(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def _silent_dialog(title: str, message: str, kind: str = "info") -> bool:
    """A plain window with no Windows message-box beep."""
    result = {"ok": False}
    root = tk.Tk()
    root.title(title)
    root.attributes("-topmost", True)
    root.resizable(False, False)
    ttk.Label(root, text=message, wraplength=420, justify="left").pack(padx=16, pady=16)

    def close(ok: bool) -> None:
        result["ok"] = ok
        root.destroy()

    btns = ttk.Frame(root)
    btns.pack(pady=10)
    if kind == "yesno":
        ttk.Button(btns, text="Yes", command=lambda: close(True)).pack(side="left", padx=6)
        ttk.Button(btns, text="No", command=lambda: close(False)).pack(side="left", padx=6)
    else:
        ttk.Button(btns, text="OK", command=lambda: close(True)).pack()
    root.mainloop()
    return bool(result["ok"])


def show_info(title: str, message: str) -> None:
    _silent_dialog(title, message, "info")


def show_error(title: str, message: str) -> None:
    _silent_dialog(title, message, "info")


def ask_yes_no(title: str, message: str) -> bool:
    return _silent_dialog(title, message, "yesno")


def first_run_dialog() -> None:
    show_info(
        "Slide Capture",
        "Slide Capture is ready.\n\n"
        "Use the big Start button, or press Ctrl+Alt+S.\n"
        "New slides are saved in Documents\\SlideCapture.\n"
        "If Wispr Flow starts taking notes, capture starts by itself.\n"
        "If Notepad or Wispr Flow is open, slides can also paste into My thoughts.\n\n"
        "The app stays quiet: no alarms, no clicking sounds.",
    )


def settings_dialog(settings: dict, on_save: Callable[[dict], None]) -> None:
    control_panel(
        settings=settings,
        sessions=None,
        status_text="Settings",
        capturing=False,
        on_save=on_save,
        on_start=lambda: None,
        on_stop=lambda: None,
        settings_only=True,
    )


def control_panel(
    settings: dict,
    sessions: SessionIndex | None,
    status_text: str,
    capturing: bool,
    on_save: Callable[[dict], None],
    on_start: Callable[[], None],
    on_stop: Callable[[], None],
    settings_only: bool = False,
) -> None:
    root = tk.Tk()
    root.title("Slide Capture")
    root.attributes("-topmost", True)
    root.minsize(560, 640)

    status = tk.StringVar(master=root, value=status_text)
    mode = tk.StringVar(master=root, value=settings.get("capture_mode") or "monitor")
    monitor = tk.StringVar(master=root, value=str(settings.get("monitor") or 1))
    window_title = tk.StringVar(master=root, value=settings.get("window_title") or "")
    keepalive = tk.BooleanVar(master=root, value=bool(settings.get("keepalive")))
    auto_update = tk.BooleanVar(master=root, value=bool(settings.get("auto_update")))
    start_win = tk.BooleanVar(master=root, value=bool(settings.get("start_with_windows")))
    change_detection = tk.BooleanVar(master=root, value=bool(settings.get("change_detection", True)))
    paste_into_notes = tk.BooleanVar(master=root, value=bool(settings.get("paste_into_notes", True)))
    quiet = tk.BooleanVar(master=root, value=bool(settings.get("quiet_notifications", True)))
    show_panel = tk.BooleanVar(master=root, value=bool(settings.get("show_control_panel", True)))
    follow_wispr = tk.BooleanVar(master=root, value=bool(settings.get("follow_wispr_flow", True)))
    notes_dir = tk.StringVar(master=root, value=str(notes_dir_from(settings)))
    poll = tk.StringVar(master=root, value=str(int(float(settings.get("poll_seconds") or 10))))
    paste_hint = tk.StringVar(master=root, value=settings.get("paste_target_hint") or "")
    # Keep every Tk variable alive for the life of the window.
    root._vars = (
        status, mode, monitor, window_title, keepalive, auto_update, start_win,
        change_detection, paste_into_notes, quiet, show_panel, follow_wispr,
        notes_dir, poll, paste_hint,
    )

    pad = {"padx": 10, "pady": 4, "sticky": "w"}
    outer = ttk.Frame(root, padding=12)
    outer.pack(fill="both", expand=True)

    ttk.Label(outer, text="Slide Capture", font=("Segoe UI", 16, "bold")).pack(anchor="w")
    ttk.Label(outer, textvariable=status).pack(anchor="w", pady=(0, 8))

    if not settings_only:
        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=6)
        start_btn = ttk.Button(actions, text="START", command=lambda: _start())
        stop_btn = ttk.Button(actions, text="STOP", command=lambda: _stop())
        start_btn.pack(side="left", padx=4)
        stop_btn.pack(side="left", padx=4)
        if capturing:
            status.set("Capturing")

    box = ttk.LabelFrame(outer, text="On / off", padding=8)
    box.pack(fill="x", pady=6)
    ttk.Checkbutton(box, text="Start and stop with Wispr Flow note taking", variable=follow_wispr).pack(anchor="w")
    ttk.Checkbutton(box, text="Save a slide only when the screen changes", variable=change_detection).pack(anchor="w")
    ttk.Checkbutton(box, text="Paste new slides into Notepad or Wispr Flow My thoughts", variable=paste_into_notes).pack(anchor="w")
    ttk.Checkbutton(box, text="Stay quiet (no pop-up sounds)", variable=quiet).pack(anchor="w")
    ttk.Checkbutton(box, text="Also save an unchanged frame every 30 seconds", variable=keepalive).pack(anchor="w")
    ttk.Checkbutton(box, text="Check for updates automatically", variable=auto_update).pack(anchor="w")
    ttk.Checkbutton(box, text="Start Slide Capture when Windows starts", variable=start_win).pack(anchor="w")
    ttk.Checkbutton(box, text="Open this window when Slide Capture starts", variable=show_panel).pack(anchor="w")

    form = ttk.LabelFrame(outer, text="Capture", padding=8)
    form.pack(fill="x", pady=6)
    ttk.Radiobutton(form, text="Whole monitor", variable=mode, value="monitor").grid(row=0, column=0, **pad)
    ttk.Radiobutton(form, text="Window title contains", variable=mode, value="window").grid(row=0, column=1, **pad)
    ttk.Label(form, text="Monitor number").grid(row=1, column=0, **pad)
    ttk.Entry(form, textvariable=monitor, width=8).grid(row=1, column=1, **pad)
    ttk.Label(form, text="Window title").grid(row=2, column=0, **pad)
    ttk.Entry(form, textvariable=window_title, width=32).grid(row=2, column=1, **pad)
    ttk.Label(form, text="Seconds between checks (10 or more)").grid(row=3, column=0, **pad)
    ttk.Entry(form, textvariable=poll, width=8).grid(row=3, column=1, **pad)
    ttk.Label(form, text="Extra paste window name").grid(row=4, column=0, **pad)
    ttk.Entry(form, textvariable=paste_hint, width=32).grid(row=4, column=1, **pad)
    ttk.Label(form, text="Notes folder").grid(row=5, column=0, **pad)
    notes_row = ttk.Frame(form)
    notes_row.grid(row=5, column=1, **pad)
    ttk.Entry(notes_row, textvariable=notes_dir, width=28).pack(side="left")

    def browse() -> None:
        chosen = filedialog.askdirectory(parent=root, initialdir=notes_dir.get())
        if chosen:
            notes_dir.set(chosen)

    ttk.Button(notes_row, text="Browse", command=browse).pack(side="left", padx=6)

    def collect() -> dict | None:
        try:
            poll_s = float(poll.get())
            mon = int(monitor.get())
        except ValueError:
            status.set("Monitor number and seconds must be numbers.")
            return None
        updated = dict(settings)
        updated.update(
            {
                "capture_mode": mode.get(),
                "monitor": max(1, mon),
                "window_title": window_title.get().strip(),
                "keepalive": bool(keepalive.get()),
                "auto_update": bool(auto_update.get()),
                "start_with_windows": bool(start_win.get()),
                "change_detection": bool(change_detection.get()),
                "paste_into_notes": bool(paste_into_notes.get()),
                "quiet_notifications": bool(quiet.get()),
                "show_control_panel": bool(show_panel.get()),
                "follow_wispr_flow": bool(follow_wispr.get()),
                "paste_target_hint": paste_hint.get().strip(),
                "notes_dir": notes_dir.get().strip(),
                "poll_seconds": max(10.0, poll_s),
            }
        )
        return updated

    def save() -> None:
        updated = collect()
        if updated is None:
            return
        on_save(updated)
        status.set("Settings saved")

    def _start() -> None:
        updated = collect()
        if updated is None:
            return
        on_save(updated)
        on_start()
        status.set("Capturing")

    def _stop() -> None:
        on_stop()
        status.set("Paused")

    btns = ttk.Frame(outer)
    btns.pack(fill="x", pady=6)
    ttk.Button(btns, text="Save settings", command=save).pack(side="left", padx=4)
    ttk.Button(btns, text="Close", command=root.destroy).pack(side="left", padx=4)

    if sessions is not None and not settings_only:
        ttk.Label(outer, text="Past captures (dates)").pack(anchor="w", pady=(10, 4))
        columns = ("title", "started", "ended", "images")
        tree = ttk.Treeview(outer, columns=columns, show="headings", height=8)
        tree.heading("title", text="Session")
        tree.heading("started", text="Started")
        tree.heading("ended", text="Stopped")
        tree.heading("images", text="Slides")
        tree.column("title", width=180)
        tree.column("started", width=140)
        tree.column("ended", width=140)
        tree.column("images", width=60)
        tree.pack(fill="both", expand=True)
        records: dict[str, SessionRecord] = {}

        def refresh() -> None:
            tree.delete(*tree.get_children())
            records.clear()
            for rec in sessions.list():
                iid = str(rec.id)
                records[iid] = rec
                tree.insert(
                    "",
                    "end",
                    iid=iid,
                    values=(rec.title, rec.started_at, rec.ended_at or "still open", rec.image_count),
                )

        def open_selected() -> None:
            sel = tree.selection()
            if sel and sel[0] in records:
                open_path(Path(records[sel[0]].folder))

        row = ttk.Frame(outer)
        row.pack(fill="x", pady=4)
        ttk.Button(row, text="Open selected folder", command=open_selected).pack(side="left", padx=4)
        ttk.Button(row, text="Refresh list", command=refresh).pack(side="left", padx=4)
        refresh()

    root.mainloop()


def picker_dialog(settings: dict, on_save: Callable[[dict], None]) -> None:
    root = tk.Tk()
    root.title("Choose what to capture")
    root.attributes("-topmost", True)
    root.geometry("520x420")

    ttk.Label(root, text="Pick a monitor or a window, then click Use selected.").pack(anchor="w", padx=10, pady=8)
    columns = ("kind", "detail")
    tree = ttk.Treeview(root, columns=columns, show="headings", height=14)
    tree.heading("kind", text="Type")
    tree.heading("detail", text="Target")
    tree.column("kind", width=90)
    tree.column("detail", width=400)
    tree.pack(fill="both", expand=True, padx=10)

    try:
        for index, mon in list_monitors():
            if index == 0:
                continue
            label = f"Monitor {index}  {mon.get('width')}x{mon.get('height')}"
            tree.insert("", "end", iid=f"mon:{index}", values=("Monitor", label))
    except Exception as exc:
        log.warning("Could not list monitors: %s", exc)

    try:
        for hwnd, title in list_windows()[:80]:
            tree.insert("", "end", iid=f"win:{hwnd}", values=("Window", title))
    except Exception as exc:
        log.warning("Could not list windows: %s", exc)

    def use_selected() -> None:
        sel = tree.selection()
        if not sel:
            return
        iid = sel[0]
        updated = dict(settings)
        if iid.startswith("mon:"):
            updated["capture_mode"] = "monitor"
            updated["monitor"] = int(iid.split(":", 1)[1])
            updated["window_title"] = ""
        else:
            title = tree.item(iid, "values")[1]
            updated["capture_mode"] = "window"
            updated["window_title"] = title
        on_save(updated)
        root.destroy()

    btns = ttk.Frame(root)
    btns.pack(pady=8)
    ttk.Button(btns, text="Use selected", command=use_selected).pack(side="left", padx=6)
    ttk.Button(btns, text="Cancel", command=root.destroy).pack(side="left", padx=6)
    root.mainloop()


def sessions_dialog(index: SessionIndex) -> None:
    root = tk.Tk()
    root.title("Slide Capture notes")
    root.attributes("-topmost", True)
    root.geometry("700x400")

    columns = ("title", "started", "ended", "images")
    tree = ttk.Treeview(root, columns=columns, show="headings")
    tree.heading("title", text="Session")
    tree.heading("started", text="Started")
    tree.heading("ended", text="Stopped")
    tree.heading("images", text="Images")
    tree.column("title", width=220)
    tree.column("started", width=160)
    tree.column("ended", width=160)
    tree.column("images", width=70)
    tree.pack(fill="both", expand=True, padx=10, pady=10)

    records: dict[str, SessionRecord] = {}

    def refresh() -> None:
        tree.delete(*tree.get_children())
        records.clear()
        for rec in index.list():
            iid = str(rec.id)
            records[iid] = rec
            tree.insert("", "end", iid=iid, values=(rec.title, rec.started_at, rec.ended_at or "", rec.image_count))

    def selected() -> SessionRecord | None:
        sel = tree.selection()
        if not sel:
            return None
        return records.get(sel[0])

    def open_folder() -> None:
        rec = selected()
        if rec:
            open_path(Path(rec.folder))

    def rename() -> None:
        rec = selected()
        if not rec:
            return
        dialog = tk.Toplevel(root)
        dialog.title("Rename session")
        value = tk.StringVar(master=dialog, value=rec.title)
        dialog._value = value
        ttk.Entry(dialog, textvariable=value, width=40).pack(padx=12, pady=12)

        def apply() -> None:
            if value.get().strip():
                index.rename(rec.id, value.get().strip())
                refresh()
            dialog.destroy()

        ttk.Button(dialog, text="Save", command=apply).pack(pady=8)

    def delete() -> None:
        rec = selected()
        if not rec:
            return
        if ask_yes_no("Delete session", f"Delete '{rec.title}' and its pictures?"):
            index.delete(rec.id, remove_files=True)
            refresh()

    btns = ttk.Frame(root)
    btns.pack(pady=8)
    ttk.Button(btns, text="Open folder", command=open_folder).pack(side="left", padx=4)
    ttk.Button(btns, text="Rename", command=rename).pack(side="left", padx=4)
    ttk.Button(btns, text="Delete", command=delete).pack(side="left", padx=4)
    ttk.Button(btns, text="Close", command=root.destroy).pack(side="left", padx=4)
    refresh()
    root.mainloop()
