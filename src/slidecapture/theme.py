"""Shared colors, type, and controls for the Windows windows."""
from __future__ import annotations

import tkinter as tk
from typing import Callable

# Semantic roles. Components read these names, not one-off hex values.
GROUND = "#f4f5f7"
SURFACE = "#ffffff"
INK = "#111827"
SECONDARY = "#4b5563"
TERTIARY = "#6b7280"
LINE = "#e5e7eb"
ACCENT = "#1d4ed8"
ACCENT_HOVER = "#1e40af"
ACCENT_PRESS = "#1e3a8a"
DANGER = "#b42318"
DANGER_HOVER = "#912018"
DANGER_PRESS = "#7a1a12"
OK = "#067647"
WARN = "#b54708"
FOCUS = "#1d4ed8"

FONT = "Segoe UI"


def font(size: int, weight: str = "normal") -> tuple:
    if weight == "normal":
        return (FONT, size)
    return (FONT, size, weight)


def apply_dialog(root: tk.Misc) -> None:
    root.configure(bg=GROUND)


class ActionButton(tk.Button):
    """Primary or quiet button. Hover darkens; press darkens one more step."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None],
        *,
        kind: str = "quiet",
        **kwargs,
    ) -> None:
        self.kind = kind
        self._rest, self._hover, self._press, fg = _palette(kind)
        super().__init__(
            parent,
            text=text,
            command=command,
            bg=self._rest,
            fg=fg,
            activebackground=self._press,
            activeforeground=fg if kind != "quiet" else INK,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=LINE if kind == "quiet" else self._rest,
            highlightcolor=FOCUS,
            font=font(11, "bold") if kind != "quiet" else font(10),
            cursor="hand2",
            padx=14,
            pady=8 if kind != "quiet" else 6,
            **kwargs,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)

    def set_kind(self, kind: str) -> None:
        self.kind = kind
        self._rest, self._hover, self._press, fg = _palette(kind)
        self.configure(
            bg=self._rest,
            fg=fg,
            activebackground=self._press,
            activeforeground=fg if kind != "quiet" else INK,
            highlightbackground=LINE if kind == "quiet" else self._rest,
            font=font(11, "bold") if kind != "quiet" else font(10),
            pady=7 if kind != "quiet" else 5,
        )

    def _on_enter(self, _event=None) -> None:
        self.configure(bg=self._hover)

    def _on_leave(self, _event=None) -> None:
        self.configure(bg=self._rest)

    def _on_press(self, _event=None) -> None:
        self.configure(bg=self._press)

    def _on_release(self, _event=None) -> None:
        self.configure(bg=self._hover)


def _palette(kind: str) -> tuple[str, str, str, str]:
    if kind == "primary":
        return ACCENT, ACCENT_HOVER, ACCENT_PRESS, "#ffffff"
    if kind == "danger":
        return DANGER, DANGER_HOVER, DANGER_PRESS, "#ffffff"
    return SURFACE, "#f3f4f6", "#e5e7eb", INK
