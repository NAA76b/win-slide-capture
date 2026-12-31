"""Small tkinter dialogs: settings, capture picker, and session list."""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable

from slidecapture.capture import list_monitors, list_windows
from slidecapture.notes import SessionIndex, SessionRecord
from slidecapture.settings import notes_dir_from
from slidecapture.store import is_store_build
from slidecapture.theme import GROUND, INK, LINE, SECONDARY, SURFACE, ActionButton, apply_dialog, font

log = logging.getLogger(__name__)


def open_path(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


def _root() -> tk.Tk:
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    return root


def show_info(title: str, message: str) -> None:
    root = _root()
    try:
        messagebox.showinfo(title, message, parent=root)
    finally:
        root.destroy()


def show_error(title: str, message: str) -> None:
    root = _root()
    try:
        messagebox.showerror(title, message, parent=root)
    finally:
        root.destroy()


def ask_yes_no(title: str, message: str) -> bool:
    root = _root()
    try:
        return bool(messagebox.askyesno(title, message, parent=root))
    finally:
        root.destroy()


def first_run_dialog() -> None:
    show_info(
        "Slide Capture",
        "Slide Capture is running in the tray (near the clock).\n\n"
        "Press Ctrl+Alt+S to start or stop capturing.\n"
        "Notes are saved in Documents\\SlideCapture.\n"
        "Each new slide is also pasted into the open Wispr Flow meeting note.\n\n"
        "Right-click the tray icon for Start, notes, settings, and Quit.",
    )


def _dialog(title: str, parent: tk.Misc | None) -> tk.Tk | tk.Toplevel:
    if parent is None:
        root: tk.Tk | tk.Toplevel = tk.Tk()
    else:
        root = tk.Toplevel(parent)
        root.transient(parent)
    root.title(title)
    apply_dialog(root)
    root.attributes("-topmost", True)
    root.resizable(False, False)
    return root


def _finish_dialog(root: tk.Tk | tk.Toplevel, parent: tk.Misc | None) -> None:
    if parent is None:
        root.mainloop()
    else:
        root.grab_set()
        parent.wait_window(root)


def settings_dialog(settings: dict, on_save: Callable[[dict], None], parent: tk.Misc | None = None) -> None:
    root = _dialog("Slide Capture settings", parent)

    mode = tk.StringVar(value=settings.get("capture_mode") or "monitor")
    monitor = tk.StringVar(value=str(settings.get("monitor") or 1))
    window_title = tk.StringVar(value=settings.get("window_title") or "")
    keepalive = tk.BooleanVar(value=bool(settings.get("keepalive")))
    paste_flow = tk.BooleanVar(value=bool(settings.get("paste_to_flow", True)))
    auto_update = tk.BooleanVar(value=bool(settings.get("auto_update")))
    start_win = tk.BooleanVar(value=bool(settings.get("start_with_windows")))
    notes_dir = tk.StringVar(value=str(notes_dir_from(settings)))
    poll = tk.StringVar(value=str(settings.get("poll_seconds") or 10))

    frm = tk.Frame(root, bg=GROUND)
    frm.pack(fill="both", expand=True, padx=20, pady=16)
    tk.Label(frm, text="Settings", bg=GROUND, fg=INK, font=font(18, "bold")).pack(anchor="w")
    tk.Label(frm, text="Capture, notes, and what happens after each new slide.", bg=GROUND, fg=SECONDARY, font=font(10)).pack(
        anchor="w", pady=(2, 12)
    )

    card = tk.Frame(frm, bg=SURFACE, highlightbackground=LINE, highlightthickness=1)
    card.pack(fill="x")
    body = tk.Frame(card, bg=SURFACE)
    body.pack(fill="x", padx=16, pady=12)

    def field(label: str) -> None:
        tk.Label(body, text=label, bg=SURFACE, fg=SECONDARY, font=font(9)).pack(anchor="w", pady=(8, 2))

    field("Capture from")
    modes = tk.Frame(body, bg=SURFACE)
    modes.pack(anchor="w")
    tk.Radiobutton(modes, text="Monitor", variable=mode, value="monitor", bg=SURFACE, fg=INK, font=font(10), activebackground=SURFACE, selectcolor=SURFACE).pack(side="left")
    tk.Radiobutton(
        modes,
        text="Window title contains",
        variable=mode,
        value="window",
        bg=SURFACE,
        fg=INK,
        font=font(10),
        activebackground=SURFACE,
        selectcolor=SURFACE,
    ).pack(side="left", padx=(12, 0))

    field("Monitor number (1 = primary)")
    tk.Entry(body, textvariable=monitor, width=8, font=font(10), relief="solid", bd=1).pack(anchor="w")

    field("Window title")
    tk.Entry(body, textvariable=window_title, width=46, font=font(10), relief="solid", bd=1).pack(anchor="w", fill="x")

    field("Seconds between checks")
    tk.Entry(body, textvariable=poll, width=8, font=font(10), relief="solid", bd=1).pack(anchor="w")

    tk.Checkbutton(
        body,
        text="Also save an unchanged frame every 30 seconds",
        variable=keepalive,
        bg=SURFACE,
        fg=INK,
        font=font(10),
        activebackground=SURFACE,
        selectcolor=SURFACE,
        anchor="w",
    ).pack(anchor="w", pady=(12, 0))
    tk.Checkbutton(
        body,
        text="Paste each new slide into the open Wispr Flow note",
        variable=paste_flow,
        bg=SURFACE,
        fg=INK,
        font=font(10),
        activebackground=SURFACE,
        selectcolor=SURFACE,
        anchor="w",
    ).pack(anchor="w", pady=(4, 0))
    if is_store_build():
        tk.Label(body, text="Updates come from the Microsoft Store.", bg=SURFACE, fg=SECONDARY, font=font(9)).pack(anchor="w", pady=(8, 0))
        tk.Label(
            body,
            text="To start with Windows, use Windows Settings > Apps > Startup.",
            bg=SURFACE,
            fg=SECONDARY,
            font=font(9),
            wraplength=420,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))
    else:
        tk.Checkbutton(
            body,
            text="Check for updates automatically",
            variable=auto_update,
            bg=SURFACE,
            fg=INK,
            font=font(10),
            activebackground=SURFACE,
            selectcolor=SURFACE,
            anchor="w",
        ).pack(anchor="w", pady=(4, 0))
        tk.Checkbutton(
            body,
            text="Start Slide Capture when Windows starts",
            variable=start_win,
            bg=SURFACE,
            fg=INK,
            font=font(10),
            activebackground=SURFACE,
            selectcolor=SURFACE,
            anchor="w",
        ).pack(anchor="w", pady=(4, 0))

    field("Notes folder")
    notes_row = tk.Frame(body, bg=SURFACE)
    notes_row.pack(fill="x")
    tk.Entry(notes_row, textvariable=notes_dir, width=40, font=font(10), relief="solid", bd=1).pack(side="left", fill="x", expand=True)

    def browse() -> None:
        chosen = filedialog.askdirectory(parent=root, initialdir=notes_dir.get())
        if chosen:
            notes_dir.set(chosen)

    ActionButton(notes_row, "Browse", browse, kind="quiet").pack(side="left", padx=(8, 0))

    def save() -> None:
        try:
            poll_s = float(poll.get())
            mon = int(monitor.get())
        except ValueError:
            messagebox.showerror("Settings", "Monitor number and poll seconds must be numbers.", parent=root)
            return
        updated = dict(settings)
        updated.update(
            {
                "capture_mode": mode.get(),
                "monitor": max(1, mon),
                "window_title": window_title.get().strip(),
                "keepalive": bool(keepalive.get()),
                "paste_to_flow": bool(paste_flow.get()),
                "auto_update": bool(auto_update.get()),
                "start_with_windows": bool(start_win.get()),
                "notes_dir": notes_dir.get().strip(),
                "poll_seconds": max(2.0, poll_s),
            }
        )
        on_save(updated)
        root.destroy()

    btns = tk.Frame(frm, bg=GROUND)
    btns.pack(fill="x", pady=(14, 0))
    ActionButton(btns, "Save", save, kind="primary").pack(side="left")
    ActionButton(btns, "Cancel", root.destroy, kind="quiet").pack(side="left", padx=(8, 0))
    _finish_dialog(root, parent)


def picker_dialog(settings: dict, on_save: Callable[[dict], None], parent: tk.Misc | None = None) -> None:
    root = _dialog("Choose what to capture", parent)
    root.resizable(True, True)
    root.geometry("520x420")

    tk.Label(root, text="Pick a monitor or a window, then click Use selected.", bg=GROUND, fg=INK, font=font(10)).pack(
        anchor="w", padx=16, pady=12
    )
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

    btns = tk.Frame(root, bg=GROUND)
    btns.pack(pady=12)
    ActionButton(btns, "Use selected", use_selected, kind="primary").pack(side="left")
    ActionButton(btns, "Cancel", root.destroy, kind="quiet").pack(side="left", padx=(8, 0))
    _finish_dialog(root, parent)


def sessions_dialog(index: SessionIndex, parent: tk.Misc | None = None) -> None:
    root = _dialog("Slide Capture notes", parent)
    root.resizable(True, True)
    root.geometry("640x400")

    columns = ("title", "started", "images")
    tree = ttk.Treeview(root, columns=columns, show="headings")
    tree.heading("title", text="Session")
    tree.heading("started", text="Started")
    tree.heading("images", text="Images")
    tree.column("title", width=280)
    tree.column("started", width=200)
    tree.column("images", width=80)
    tree.pack(fill="both", expand=True, padx=10, pady=10)

    records: dict[str, SessionRecord] = {}

    def refresh() -> None:
        tree.delete(*tree.get_children())
        records.clear()
        for rec in index.list():
            iid = str(rec.id)
            records[iid] = rec
            tree.insert("", "end", iid=iid, values=(rec.title, rec.started_at, rec.image_count))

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
        new_title = simpledialog.askstring("Rename session", "New name:", initialvalue=rec.title, parent=root)
        if new_title:
            index.rename(rec.id, new_title)
            refresh()

    def delete() -> None:
        rec = selected()
        if not rec:
            return
        if messagebox.askyesno("Delete session", f"Delete '{rec.title}' and its pictures?", parent=root):
            index.delete(rec.id, remove_files=True)
            refresh()

    btns = tk.Frame(root, bg=GROUND)
    btns.pack(pady=12)
    ActionButton(btns, "Open folder", open_folder, kind="quiet").pack(side="left", padx=(0, 8))
    ActionButton(btns, "Rename", rename, kind="quiet").pack(side="left", padx=(0, 8))
    ActionButton(btns, "Delete", delete, kind="quiet").pack(side="left", padx=(0, 8))
    ActionButton(btns, "Close", root.destroy, kind="quiet").pack(side="left")
    refresh()
    _finish_dialog(root, parent)
