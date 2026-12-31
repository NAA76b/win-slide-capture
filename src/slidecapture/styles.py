"""Eight Slide Capture window styles, one visual system per design site."""
from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont

STYLES = (
    ("inspora", "Inspora", "White archive, filter pills, captioned cards"),
    ("affectui", "affectUI", "Centered headline, pill pair, quiet hairline cards"),
    ("horizonx", "HorizonX", "Black promo bar, oversized headline, pill actions"),
    ("landdding", "Landdding", "Warm gallery, search pill, stat strip, preview cards"),
    ("bencho", "Bencho", "Centered type, one black pill, soft gray cards"),
    ("sixtyfps", "60fps", "iOS gray canvas, chips, grouped lists, blue action"),
    ("boardui", "BoardUI", "Dashboard rail, rounded KPI cards, blue primary"),
    ("transitions", "Transitions", "Prompt stage, filter chips, motion on state changes"),
)

STYLE_IDS = tuple(item[0] for item in STYLES)


def style_title(style_id: str) -> str:
    for key, title, _principle in STYLES:
        if key == style_id:
            return title
    return "affectUI"


def _font(family: str, size: int, weight: str = "normal"):
    return (family, size) if weight == "normal" else (family, size, weight)


def _round_rect(canvas: tk.Canvas, x1, y1, x2, y2, radius, **kwargs):
    radius = max(0, min(radius, (x2 - x1) / 2, (y2 - y1) / 2))
    points = [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=12, **kwargs)


class StyleButton(tk.Canvas):
    """Pill or rounded control that still answers cget('text') and set_kind."""

    def __init__(
        self,
        parent,
        text,
        command,
        *,
        bg,
        fg,
        hover,
        press,
        font,
        padx=14,
        pady=7,
        radius=8,
        stretch=False,
        outline=None,
        ground=None,
    ):
        self.kind = "primary"
        self._text = text
        self._command = command
        self._primary = (bg, hover, press, fg, outline)
        self._fill = bg
        self._hover = hover
        self._press = press
        self._fg = fg
        self._outline = outline
        self._font = font
        self._padx = padx
        self._pady = pady
        self._radius = radius
        self._stretch = stretch
        ground = ground or parent.cget("bg")
        face = tkfont.Font(font=font)
        width = face.measure(text) + padx * 2
        height = face.metrics("linespace") + pady * 2
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=ground,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._ground = ground
        self.bind("<Enter>", lambda _e: self._paint(self._hover))
        self.bind("<Leave>", lambda _e: self._paint(self._fill))
        self.bind("<ButtonPress-1>", lambda _e: self._paint(self._press))
        self.bind("<ButtonRelease-1>", self._release)
        if stretch:
            self.bind("<Configure>", lambda _e: self._paint(self._fill))
        self._paint(self._fill)

    def _release(self, _event) -> None:
        self._paint(self._hover)
        if callable(self._command):
            self._command()

    def _paint(self, fill: str) -> None:
        self.delete("all")
        width = max(self.winfo_width(), int(self.cget("width")))
        height = max(self.winfo_height(), int(self.cget("height")))
        if not self._stretch:
            face = tkfont.Font(font=self._font)
            width = face.measure(self._text) + self._padx * 2
            height = face.metrics("linespace") + self._pady * 2
            self.configure(width=width, height=height)
        _round_rect(
            self,
            1,
            1,
            width - 2,
            height - 2,
            self._radius,
            fill=fill,
            outline=self._outline or fill,
        )
        self.create_text(width / 2, height / 2, text=self._text, fill=self._fg, font=self._font)

    def cget(self, key):
        if key == "text":
            return self._text
        return super().cget(key)

    def configure(self, cnf=None, **kwargs):
        if isinstance(cnf, dict):
            kwargs = {**cnf, **kwargs}
        elif cnf is not None:
            return super().configure(cnf)
        if "text" in kwargs:
            self._text = kwargs.pop("text")
            self._paint(self._fill)
        if kwargs:
            return super().configure(**kwargs)
        return None

    config = configure

    def set_kind(self, kind: str) -> None:
        self.kind = kind
        if kind == "danger":
            self._fill, self._hover, self._press = "#b42318", "#912018", "#7a1a12"
            self._fg = "white"
            self._outline = None
        else:
            bg, hover, press, fg, outline = self._primary
            self._fill, self._hover, self._press, self._fg, self._outline = bg, hover, press, fg, outline
        self._paint(self._fill)


class RoundCard(tk.Frame):
    def __init__(self, parent, *, fill, ground, radius=18, pad=12, outline=None):
        super().__init__(parent, bg=ground)
        self._fill = fill
        self._ground = ground
        self._radius = radius
        self._pad = pad
        self._outline = outline or fill
        self.canvas = tk.Canvas(self, bg=ground, highlightthickness=0, bd=0, width=1, height=10)
        self.canvas.pack(fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=fill)
        self._window = self.canvas.create_window(pad, pad, window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._sync)
        self.canvas.bind("<Configure>", self._sync)

    def _sync(self, _event=None) -> None:
        width = max(self.canvas.winfo_width(), 40)
        height = self.body.winfo_reqheight() + self._pad * 2
        if int(self.canvas.cget("height")) != height:
            self.canvas.configure(height=height)
        self.canvas.delete("shape")
        _round_rect(
            self.canvas,
            1,
            1,
            width - 2,
            height - 2,
            self._radius,
            fill=self._fill,
            outline=self._outline,
            tags="shape",
        )
        self.canvas.tag_lower("shape")
        self.canvas.coords(self._window, self._pad, self._pad)
        self.canvas.itemconfigure(self._window, width=max(width - self._pad * 2, 1))


def build(window, style_id: str) -> None:
    builders = {
        "inspora": _inspora,
        "affectui": _affectui,
        "horizonx": _horizonx,
        "landdding": _landdding,
        "bencho": _bencho,
        "sixtyfps": _sixtyfps,
        "boardui": _boardui,
        "transitions": _transitions,
    }
    builders.get(style_id, _affectui)(window)


def _fact(window, parent, label, variable, *, bg, label_fg, value_fg, family, label_size=8, value_size=10):
    block = tk.Frame(parent, bg=bg)
    block.pack(fill="x", pady=3)
    tk.Label(block, text=label, bg=bg, fg=label_fg, font=_font(family, label_size), anchor="w").pack(anchor="w")
    value = tk.Label(block, textvariable=variable, bg=bg, fg=value_fg, font=_font(family, value_size), anchor="w", justify="left")
    value.pack(fill="x")
    window._fact_labels[id(variable)] = value
    return value


def _links(parent, ground, items, *, fg, font, pady=2):
    row = tk.Frame(parent, bg=ground)
    row.pack(fill="x", pady=(8, 0))
    for text, command in items:
        link = tk.Label(row, text=text, bg=ground, fg=fg, font=font, cursor="hand2", padx=6, pady=pady)
        link.pack(side="left")
        link.bind("<Button-1>", lambda _e, chosen=command: chosen())
    return row


def _secondary_commands(window):
    return (
        ("Open notes", window.app.open_notes),
        ("Sessions", window._sessions),
        ("Settings", window._settings),
        ("Styles", window._styles),
        ("Quit", lambda: window.app.quit(False)),
    )


def _inspora(window) -> None:
    bg, ink, mute, card = "#ffffff", "#111111", "#6b6b6b", "#f4f4f4"
    family = "Segoe UI"
    window.root.configure(bg=bg)
    window.style_colors = {"ready": ink, "capturing": ink, "recovering": "#8a5a00", "width": 520}
    pad = tk.Frame(window.root, bg=bg)
    pad.pack(fill="both", expand=True, padx=18, pady=14)

    top = tk.Frame(pad, bg=bg)
    top.pack(fill="x")
    tk.Label(top, text="Slide Capture", bg=bg, fg=ink, font=_font(family, 15, "bold")).pack(side="left")
    tk.Label(top, text="Archive", bg=bg, fg=mute, font=_font(family, 10)).pack(side="right")

    filters = tk.Frame(pad, bg=bg)
    filters.pack(fill="x", pady=(12, 10))
    for text, active in (("All", True), ("Ready", False), ("Slides", False), ("Notes", False)):
        StyleButton(
            filters,
            text,
            lambda: None,
            bg=ink if active else bg,
            fg="white" if active else mute,
            hover="#000000" if active else "#f3f3f3",
            press="#000000" if active else "#ececec",
            font=_font(family, 9, "bold" if active else "normal"),
            padx=12,
            pady=4,
            radius=14,
            ground=bg,
        ).pack(side="left", padx=(0, 6))

    stage = RoundCard(pad, fill=card, ground=bg, radius=22, pad=16)
    stage.pack(fill="x")
    window.status_label = tk.Label(stage.body, textvariable=window.status_var, bg=ink, fg="white", font=_font(family, 9, "bold"), padx=10, pady=3)
    window.status_label.pack(anchor="w")
    tk.Label(stage.body, textvariable=window.status_detail_var, bg=card, fg=ink, font=_font(family, 18), wraplength=430, justify="left", anchor="w").pack(fill="x", pady=(10, 4))
    window.detail_label = None
    count_row = tk.Frame(stage.body, bg=card)
    count_row.pack(fill="x")
    tk.Label(count_row, text="Slides kept", bg=card, fg=mute, font=_font(family, 9)).pack(side="left")
    tk.Label(count_row, textvariable=window.count_var, bg=card, fg=ink, font=_font(family, 16, "bold")).pack(side="right")

    facts = RoundCard(pad, fill="#fafafa", ground=bg, radius=16, pad=12, outline="#ececec")
    facts.pack(fill="x", pady=(10, 0))
    _fact(window, facts.body, "Wispr Flow", window.flow_var, bg="#fafafa", label_fg=mute, value_fg=ink, family=family, label_size=8, value_size=10)
    _fact(window, facts.body, "Capturing", window.target_var, bg="#fafafa", label_fg=mute, value_fg=ink, family=family, label_size=8, value_size=10)
    _fact(window, facts.body, "Last action", window.action_var, bg="#fafafa", label_fg=mute, value_fg=ink, family=family, label_size=8, value_size=10)

    window.action_btn = StyleButton(pad, "Start capturing", window._toggle, bg=ink, fg="white", hover="#000000", press="#000000", font=_font(family, 11, "bold"), pady=8, radius=18, stretch=True, ground=bg)
    window.action_btn.pack(fill="x", pady=(12, 0))
    _links(pad, bg, _secondary_commands(window), fg=mute, font=_font(family, 9))
    tk.Label(pad, text="Closing this window leaves Slide Capture in the tray.", bg=bg, fg=mute, font=_font(family, 8)).pack(anchor="w", pady=(8, 0))


def _affectui(window) -> None:
    bg, ink, mute, line = "#ffffff", "#171717", "#737373", "#e5e5e5"
    family = "Segoe UI"
    window.root.configure(bg=bg)
    window.style_colors = {"ready": ink, "capturing": "#166534", "recovering": "#a16207", "width": 520}
    pad = tk.Frame(window.root, bg=bg)
    pad.pack(fill="both", expand=True, padx=28, pady=20)

    eyebrow = StyleButton(pad, "Live capture", lambda: None, bg="#f4f4f5", fg=mute, hover="#ececee", press="#e4e4e7", font=_font(family, 8), padx=10, pady=3, radius=12, ground=bg)
    eyebrow.pack()
    tk.Label(pad, text="Slide Capture", bg=bg, fg=ink, font=_font("Segoe UI Semibold", 28)).pack(pady=(10, 0))
    tk.Label(pad, text="Saves each new shared slide and pastes it into your Wispr Flow note.", bg=bg, fg=mute, font=_font(family, 10), wraplength=420, justify="center").pack(pady=(6, 12))

    actions = tk.Frame(pad, bg=bg)
    actions.pack()
    window.action_btn = StyleButton(actions, "Start capturing", window._toggle, bg=ink, fg="white", hover="#000000", press="#000000", font=_font(family, 10, "bold"), padx=16, pady=7, radius=16, ground=bg)
    window.action_btn.pack(side="left", padx=(0, 8))
    StyleButton(actions, "Styles", window._styles, bg=bg, fg=ink, hover="#f5f5f5", press="#ececec", font=_font(family, 10), padx=16, pady=7, radius=16, outline=line, ground=bg).pack(side="left")

    status = RoundCard(pad, fill=bg, ground=bg, radius=16, pad=14, outline=line)
    status.pack(fill="x", pady=(16, 0))
    row = tk.Frame(status.body, bg=bg)
    row.pack(fill="x")
    window.status_label = tk.Label(row, textvariable=window.status_var, bg="#f5f5f5", fg=ink, font=_font(family, 9, "bold"), padx=8, pady=2)
    window.status_label.pack(side="left")
    tk.Label(row, textvariable=window.count_var, bg=bg, fg=mute, font=_font(family, 10)).pack(side="right")
    tk.Label(status.body, textvariable=window.status_detail_var, bg=bg, fg=ink, font=_font(family, 11), wraplength=420, justify="left", anchor="w").pack(fill="x", pady=(8, 0))
    tk.Label(status.body, text="Ctrl+Alt+S starts and stops capture.", bg=bg, fg=mute, font=_font(family, 9)).pack(anchor="w", pady=(4, 0))

    guide = RoundCard(pad, fill=bg, ground=bg, radius=16, pad=14, outline=line)
    guide.pack(fill="x", pady=(8, 0))
    tk.Label(guide.body, text="Before you start", bg=bg, fg=ink, font=_font(family, 11, "bold")).pack(anchor="w")
    for line_text in (
        "Open the Wispr Flow meeting note and stay on My thoughts.",
        "Join the Teams, Zoom, or Meet call.",
        "Press Start when the share begins.",
    ):
        tk.Label(guide.body, text=line_text, bg=bg, fg=mute, font=_font(family, 9), anchor="w", wraplength=420, justify="left").pack(anchor="w", pady=(5, 0))

    facts = tk.Frame(pad, bg=bg)
    facts.pack(fill="x", pady=(8, 0))
    _fact(window, facts, "Wispr Flow", window.flow_var, bg=bg, label_fg=mute, value_fg=ink, family=family)
    _fact(window, facts, "Capturing", window.target_var, bg=bg, label_fg=mute, value_fg=ink, family=family)
    _fact(window, facts, "Last action", window.action_var, bg=bg, label_fg=mute, value_fg=ink, family=family)
    _links(pad, bg, tuple(item for item in _secondary_commands(window) if item[0] != "Styles"), fg=mute, font=_font(family, 9))


def _horizonx(window) -> None:
    bg, ink, mute = "#ffffff", "#111111", "#5c5c5c"
    family = "Segoe UI"
    window.root.configure(bg=bg)
    window.style_colors = {"ready": "white", "capturing": "white", "recovering": "#f5d08a", "width": 540}
    bar = tk.Frame(window.root, bg="#111111")
    bar.pack(fill="x")
    tk.Label(bar, text="Capture each shared slide", bg="#111111", fg="white", font=_font(family, 9)).pack(side="left", padx=16, pady=8)
    window.status_label = tk.Label(bar, textvariable=window.status_var, bg="#111111", fg="white", font=_font(family, 9, "bold"))
    window.status_label.pack(side="right", padx=16)

    pad = tk.Frame(window.root, bg=bg)
    pad.pack(fill="both", expand=True, padx=28, pady=18)
    tk.Label(pad, text="The slide capture\nfor the meeting.", bg=bg, fg=ink, font=_font("Segoe UI Semibold", 28), justify="center").pack()
    tk.Label(pad, textvariable=window.status_detail_var, bg=bg, fg=mute, font=_font(family, 11), wraplength=440, justify="center").pack(pady=(8, 0))

    count = tk.Frame(pad, bg=bg)
    count.pack(pady=(14, 0))
    tk.Label(count, textvariable=window.count_var, bg=bg, fg=ink, font=_font("Segoe UI Semibold", 34)).pack(side="left")
    tk.Label(count, text="slides saved", bg=bg, fg=mute, font=_font(family, 11)).pack(side="left", padx=(8, 0), pady=(16, 0))

    actions = tk.Frame(pad, bg=bg)
    actions.pack(pady=(12, 0))
    window.action_btn = StyleButton(actions, "Start capturing", window._toggle, bg=ink, fg="white", hover="#000000", press="#000000", font=_font(family, 10, "bold"), padx=18, pady=8, radius=18, ground=bg)
    window.action_btn.pack(side="left", padx=(0, 8))
    StyleButton(actions, "Open notes", window.app.open_notes, bg=bg, fg=ink, hover="#f5f5f5", press="#ececec", font=_font(family, 10), padx=16, pady=8, radius=18, outline="#dddddd", ground=bg).pack(side="left")

    facts = tk.Frame(pad, bg=bg)
    facts.pack(fill="x", pady=(16, 0))
    _fact(window, facts, "WISPR FLOW", window.flow_var, bg=bg, label_fg=mute, value_fg=ink, family=family, label_size=8, value_size=10)
    _fact(window, facts, "CAPTURING", window.target_var, bg=bg, label_fg=mute, value_fg=ink, family=family, label_size=8, value_size=10)
    _fact(window, facts, "LAST ACTION", window.action_var, bg=bg, label_fg=mute, value_fg=ink, family=family, label_size=8, value_size=10)
    _links(pad, bg, tuple(item for item in _secondary_commands(window) if item[0] != "Open notes"), fg=ink, font=_font(family, 9))
    tk.Label(pad, text="Closing this window leaves Slide Capture in the tray.", bg=bg, fg=mute, font=_font(family, 8)).pack(pady=(8, 0))


def _landdding(window) -> None:
    bg, ink, mute, card = "#f3f3f1", "#1c1917", "#78716c", "#ffffff"
    family = "Segoe UI"
    window.root.configure(bg=bg)
    window.style_colors = {"ready": ink, "capturing": "#166534", "recovering": "#a16207", "width": 560}
    pad = tk.Frame(window.root, bg=bg)
    pad.pack(fill="both", expand=True, padx=16, pady=14)

    search = RoundCard(pad, fill=card, ground=bg, radius=20, pad=8, outline="#e7e5e4")
    search.pack(fill="x")
    search_row = tk.Frame(search.body, bg=card)
    search_row.pack(fill="x")
    tk.Label(search_row, text="Slide Capture", bg=card, fg=ink, font=_font(family, 11, "bold")).pack(side="left", padx=6)
    tk.Label(search_row, text="Shared slides, saved as they change", bg=card, fg=mute, font=_font(family, 9)).pack(side="left", padx=8)

    tk.Label(pad, text="UPDATED WHILE YOU PRESENT", bg=bg, fg="#15803d", font=_font(family, 8, "bold")).pack(anchor="w", pady=(12, 0))
    tk.Label(pad, text="Inspirational slides,\nkept from the call.", bg=bg, fg=ink, font=_font("Segoe UI Semibold", 22), justify="left").pack(anchor="w", pady=(2, 8))

    stats = RoundCard(pad, fill=card, ground=bg, radius=16, pad=8)
    stats.pack(fill="x")
    stat_row = tk.Frame(stats.body, bg=card)
    stat_row.pack(fill="x")
    window.status_label = None
    for label, variable in (("STATUS", window.status_var), ("SLIDES", window.count_var)):
        cell = tk.Frame(stat_row, bg=card)
        cell.pack(side="left", fill="x", expand=True, padx=6)
        tk.Label(cell, text=label, bg=card, fg=mute, font=_font(family, 7, "bold")).pack(anchor="w")
        value = tk.Label(cell, textvariable=variable, bg=card, fg=ink, font=_font(family, 14, "bold"), anchor="w")
        value.pack(anchor="w")
        if variable is window.status_var:
            window.status_label = value

    chips = tk.Frame(pad, bg=bg)
    chips.pack(fill="x", pady=(8, 0))
    for text in ("Teams", "Zoom", "Meet", "Wispr Flow"):
        StyleButton(chips, text, lambda: None, bg=card, fg=ink, hover="#fafaf9", press="#e7e5e4", font=_font(family, 8), padx=10, pady=3, radius=12, ground=bg).pack(side="left", padx=(0, 6))

    preview = RoundCard(pad, fill=card, ground=bg, radius=18, pad=12)
    preview.pack(fill="x", pady=(10, 0))
    tk.Label(preview.body, textvariable=window.status_detail_var, bg=card, fg=ink, font=_font(family, 12), wraplength=480, justify="left", anchor="w").pack(fill="x")
    _fact(window, preview.body, "Wispr Flow", window.flow_var, bg=card, label_fg=mute, value_fg=ink, family=family)
    _fact(window, preview.body, "Capturing", window.target_var, bg=card, label_fg=mute, value_fg=ink, family=family)
    _fact(window, preview.body, "Last action", window.action_var, bg=card, label_fg=mute, value_fg=ink, family=family)

    window.action_btn = StyleButton(pad, "Start capturing", window._toggle, bg=ink, fg="white", hover="#000000", press="#000000", font=_font(family, 11, "bold"), pady=8, radius=18, stretch=True, ground=bg)
    window.action_btn.pack(fill="x", pady=(12, 0))
    _links(pad, bg, _secondary_commands(window), fg=ink, font=_font(family, 9))


def _bencho(window) -> None:
    bg, ink, mute, soft = "#ffffff", "#111111", "#6b7280", "#f3f4f6"
    family = "Segoe UI"
    window.root.configure(bg=bg)
    window.style_colors = {"ready": ink, "capturing": ink, "recovering": ink, "width": 520}
    pad = tk.Frame(window.root, bg=bg)
    pad.pack(fill="both", expand=True, padx=24, pady=18)
    tk.Label(pad, text="Slide Capture", bg=bg, fg=mute, font=_font(family, 10)).pack()
    window.status_label = tk.Label(pad, textvariable=window.status_var, bg=bg, fg=ink, font=_font("Segoe UI Semibold", 30))
    window.status_label.pack(pady=(4, 0))
    tk.Label(pad, textvariable=window.status_detail_var, bg=bg, fg=mute, font=_font(family, 10), wraplength=420, justify="center").pack(pady=(4, 10))
    window.action_btn = StyleButton(pad, "Start capturing", window._toggle, bg=ink, fg="white", hover="#000000", press="#000000", font=_font(family, 10, "bold"), padx=18, pady=8, radius=18, ground=bg)
    window.action_btn.pack()

    count = RoundCard(pad, fill=soft, ground=bg, radius=22, pad=14)
    count.pack(fill="x", pady=(16, 0))
    tk.Label(count.body, text="Slides saved", bg=soft, fg=mute, font=_font(family, 9)).pack(anchor="w")
    tk.Label(count.body, textvariable=window.count_var, bg=soft, fg=ink, font=_font("Segoe UI Semibold", 26)).pack(anchor="w")

    facts = RoundCard(pad, fill=soft, ground=bg, radius=22, pad=14)
    facts.pack(fill="x", pady=(8, 0))
    _fact(window, facts.body, "Wispr Flow", window.flow_var, bg=soft, label_fg=mute, value_fg=ink, family=family)
    _fact(window, facts.body, "Capturing", window.target_var, bg=soft, label_fg=mute, value_fg=ink, family=family)
    _fact(window, facts.body, "Last action", window.action_var, bg=soft, label_fg=mute, value_fg=ink, family=family)

    steps = RoundCard(pad, fill=soft, ground=bg, radius=22, pad=14)
    steps.pack(fill="x", pady=(8, 0))
    tk.Label(steps.body, text="Before you start", bg=soft, fg=ink, font=_font(family, 11, "bold")).pack(anchor="w")
    for index, line_text in enumerate(("Open the Wispr Flow note.", "Join the call.", "Press Start when the share begins."), start=1):
        tk.Label(steps.body, text=f"{index}   {line_text}", bg=soft, fg=ink, font=_font(family, 9), anchor="w").pack(anchor="w", pady=(4, 0))
    _links(pad, bg, _secondary_commands(window), fg=ink, font=_font(family, 9))


def _sixtyfps(window) -> None:
    bg, ink, mute, card, blue = "#f2f2f7", "#000000", "#8e8e93", "#ffffff", "#007aff"
    family = "Segoe UI"
    window.root.configure(bg=bg)
    window.style_colors = {"ready": ink, "capturing": "#34c759", "recovering": "#ff9f0a", "width": 500}
    pad = tk.Frame(window.root, bg=bg)
    pad.pack(fill="both", expand=True, padx=16, pady=12)
    tk.Label(pad, text="SLIDES", bg=bg, fg="#d1d1d6", font=_font("Segoe UI Semibold", 36)).pack(anchor="w")
    tk.Label(pad, text="Slide Capture", bg=bg, fg=ink, font=_font("Segoe UI Semibold", 26)).pack(anchor="w")
    tk.Label(pad, text="Live capture", bg=bg, fg=mute, font=_font(family, 12)).pack(anchor="w", pady=(0, 8))

    chips = tk.Frame(pad, bg=bg)
    chips.pack(fill="x", pady=(0, 10))
    for text in ("Ready", "Slides", "Flow", "Notes"):
        StyleButton(chips, text, lambda: None, bg=card, fg=ink, hover="#f7f7fa", press="#e5e5ea", font=_font(family, 9), padx=10, pady=4, radius=12, ground=bg).pack(side="left", padx=(0, 6))

    group = RoundCard(pad, fill=card, ground=bg, radius=14, pad=0)
    group.pack(fill="x")
    window.status_label = tk.Label(group.body, textvariable=window.status_var, bg=card, fg=ink, font=_font(family, 16, "bold"), anchor="w")
    window.status_label.pack(fill="x", padx=14, pady=(12, 0))
    tk.Label(group.body, textvariable=window.status_detail_var, bg=card, fg=mute, font=_font(family, 10), wraplength=420, justify="left", anchor="w").pack(fill="x", padx=14, pady=(2, 10))

    group2 = RoundCard(pad, fill=card, ground=bg, radius=14, pad=0)
    group2.pack(fill="x", pady=(10, 0))
    count_row = tk.Frame(group2.body, bg=card)
    count_row.pack(fill="x", padx=14, pady=8)
    tk.Label(count_row, text="Slides saved", bg=card, fg=ink, font=_font(family, 11)).pack(side="left")
    tk.Label(count_row, textvariable=window.count_var, bg=card, fg=mute, font=_font(family, 11)).pack(side="right")
    tk.Frame(group2.body, bg="#e5e5ea", height=1).pack(fill="x", padx=14)
    for label, variable in (("Wispr Flow", window.flow_var), ("Capturing", window.target_var), ("Last action", window.action_var)):
        row = tk.Frame(group2.body, bg=card)
        row.pack(fill="x", padx=14, pady=8)
        tk.Label(row, text=label, bg=card, fg=ink, font=_font(family, 11), anchor="w").pack(anchor="w")
        value = tk.Label(row, textvariable=variable, bg=card, fg=mute, font=_font(family, 10), anchor="w", justify="left")
        value.pack(fill="x")
        window._fact_labels[id(variable)] = value
        tk.Frame(group2.body, bg="#e5e5ea", height=1).pack(fill="x", padx=14)

    window.action_btn = StyleButton(pad, "Start capturing", window._toggle, bg=blue, fg="white", hover="#0066d6", press="#0055b3", font=_font(family, 12, "bold"), pady=9, radius=12, stretch=True, ground=bg)
    window.action_btn.pack(fill="x", pady=(12, 0))
    _links(pad, bg, _secondary_commands(window), fg=blue, font=_font(family, 10))
    tk.Label(pad, text="Closing this window leaves Slide Capture in the tray.", bg=bg, fg=mute, font=_font(family, 9)).pack(anchor="w", pady=(8, 0))


def _boardui(window) -> None:
    bg, ink, mute, card, line, blue = "#f7f8fa", "#111827", "#6b7280", "#ffffff", "#e5e7eb", "#2563eb"
    family = "Segoe UI"
    window.root.configure(bg=bg)
    window.style_colors = {"ready": ink, "capturing": "#067647", "recovering": "#b54708", "width": 680}
    shell = tk.Frame(window.root, bg=bg)
    shell.pack(fill="both", expand=True)

    rail = tk.Frame(shell, bg="#111827", width=72)
    rail.pack(side="left", fill="y")
    rail.pack_propagate(False)
    tk.Label(rail, text="SC", bg="#111827", fg="white", font=_font(family, 12, "bold")).pack(pady=(16, 12))
    for text, command in (("Notes", window.app.open_notes), ("Log", window._sessions), ("Set", window._settings), ("Look", window._styles)):
        item = tk.Label(rail, text=text, bg="#111827", fg="#d1d5db", font=_font(family, 8), cursor="hand2", pady=6)
        item.pack(fill="x")
        item.bind("<Button-1>", lambda _e, chosen=command: chosen())

    pad = tk.Frame(shell, bg=bg)
    pad.pack(side="left", fill="both", expand=True, padx=14, pady=12)
    tk.Label(pad, text="Overview", bg=bg, fg=ink, font=_font("Segoe UI Semibold", 22)).pack(anchor="w")
    tk.Label(pad, text="Slide Capture", bg=bg, fg=mute, font=_font(family, 10)).pack(anchor="w", pady=(0, 8))

    stats = tk.Frame(pad, bg=bg)
    stats.pack(fill="x")
    window.status_label = None
    for label, variable in (("Status", window.status_var), ("Slides", window.count_var), ("Session", window.action_var)):
        card_w = RoundCard(stats, fill=card, ground=bg, radius=18, pad=10, outline=line)
        card_w.pack(side="left", fill="both", expand=True, padx=(0, 8))
        tk.Label(card_w.body, text=label, bg=card, fg=mute, font=_font(family, 8, "bold")).pack(anchor="w")
        value = tk.Label(card_w.body, textvariable=variable, bg=card, fg=ink, font=_font(family, 12, "bold"), wraplength=160, justify="left", anchor="w")
        value.pack(fill="x", pady=(2, 0))
        if variable is window.status_var:
            window.status_label = value

    panel = RoundCard(pad, fill=card, ground=bg, radius=18, pad=12, outline=line)
    panel.pack(fill="x", pady=(10, 0))
    tk.Label(panel.body, textvariable=window.status_detail_var, bg=card, fg=ink, font=_font(family, 11), wraplength=430, justify="left", anchor="w").pack(fill="x")
    tk.Label(panel.body, text="Wispr Flow", bg=card, fg=mute, font=_font(family, 8), anchor="w").pack(anchor="w", pady=(6, 0))
    tk.Label(panel.body, textvariable=window.flow_var, bg=card, fg=ink, font=_font(family, 10), wraplength=520, justify="left", anchor="w").pack(fill="x")
    tk.Label(panel.body, text="Capturing", bg=card, fg=mute, font=_font(family, 8), anchor="w").pack(anchor="w", pady=(6, 0))
    tk.Label(panel.body, textvariable=window.target_var, bg=card, fg=ink, font=_font(family, 10), wraplength=520, justify="left", anchor="w").pack(fill="x")

    steps = RoundCard(pad, fill=card, ground=bg, radius=18, pad=12, outline=line)
    steps.pack(fill="x", pady=(8, 0))
    tk.Label(steps.body, text="Before you start", bg=card, fg=ink, font=_font(family, 11, "bold")).pack(anchor="w")
    for line_text in ("Open the Wispr Flow note.", "Join the call.", "Press Start when sharing begins."):
        tk.Label(steps.body, text=line_text, bg=card, fg=mute, font=_font(family, 9), anchor="w").pack(anchor="w", pady=(3, 0))

    window.action_btn = StyleButton(pad, "Start capturing", window._toggle, bg=blue, fg="white", hover="#1d4ed8", press="#1e40af", font=_font(family, 11, "bold"), pady=8, radius=12, stretch=True, ground=bg)
    window.action_btn.pack(fill="x", pady=(10, 0))
    quit_link = tk.Label(pad, text="Quit", bg=bg, fg=mute, font=_font(family, 9), cursor="hand2")
    quit_link.pack(anchor="e", pady=(6, 0))
    quit_link.bind("<Button-1>", lambda _e: window.app.quit(False))


def _transitions(window) -> None:
    bg, ink, mute, line = "#ffffff", "#171717", "#737373", "#e7e5e4"
    family = "Segoe UI"
    window.root.configure(bg=bg)
    window.style_colors = {"ready": ink, "capturing": "#166534", "recovering": "#a16207", "width": 520}
    window.motion = True
    pad = tk.Frame(window.root, bg=bg)
    pad.pack(fill="both", expand=True, padx=22, pady=16)
    tk.Label(pad, text="UI motion", bg=bg, fg=mute, font=_font(family, 10)).pack()
    tk.Label(pad, text="Slide Capture", bg=bg, fg=ink, font=_font("Segoe UI Semibold", 26)).pack()
    tk.Label(pad, text="State changes stay in place.", bg=bg, fg=mute, font=_font(family, 10)).pack(pady=(2, 10))

    stage = RoundCard(pad, fill="#fafaf9", ground=bg, radius=22, pad=14, outline=line)
    stage.pack(fill="x")
    window.status_label = tk.Label(stage.body, textvariable=window.status_var, bg="#fafaf9", fg=ink, font=_font("Segoe UI Semibold", 20))
    window.status_label.pack(anchor="w")
    window.detail_label = tk.Label(stage.body, textvariable=window.status_detail_var, bg="#fafaf9", fg=mute, font=_font(family, 10), wraplength=430, justify="left", anchor="w")
    window.detail_label.pack(fill="x", pady=(4, 8))
    count_row = tk.Frame(stage.body, bg="#fafaf9")
    count_row.pack(fill="x")
    tk.Label(count_row, text="Slides saved", bg="#fafaf9", fg=mute, font=_font(family, 9)).pack(side="left")
    window.count_label = tk.Label(count_row, textvariable=window.count_var, bg="#fafaf9", fg=ink, font=_font(family, 16, "bold"))
    window.count_label.pack(side="right")

    chips = tk.Frame(pad, bg=bg)
    chips.pack(fill="x", pady=(10, 0))
    for text in ("All", "Flow", "Target", "Last"):
        StyleButton(chips, text, lambda: None, bg=bg, fg=ink, hover="#f5f5f4", press="#ececeb", font=_font(family, 8), padx=10, pady=3, radius=12, outline=line, ground=bg).pack(side="left", padx=(0, 6))

    for label, variable in (("Flow", window.flow_var), ("Target", window.target_var), ("Last", window.action_var)):
        chip = RoundCard(pad, fill="#f5f5f4", ground=bg, radius=14, pad=8)
        chip.pack(fill="x", pady=(6, 0))
        tk.Label(chip.body, text=label, bg="#f5f5f4", fg=mute, font=_font(family, 8, "bold")).pack(anchor="w")
        value = tk.Label(chip.body, textvariable=variable, bg="#f5f5f4", fg=ink, font=_font(family, 10), anchor="w")
        value.pack(fill="x")
        window._fact_labels[id(variable)] = value

    window.action_btn = StyleButton(pad, "Start capturing", window._toggle, bg=ink, fg="white", hover="#000000", press="#000000", font=_font(family, 11, "bold"), pady=8, radius=18, stretch=True, ground=bg)
    window.action_btn.pack(fill="x", pady=(10, 0))
    _links(pad, bg, _secondary_commands(window), fg=mute, font=_font(family, 9))
