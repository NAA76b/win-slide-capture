"""Window styles, one visual system per design site."""

STYLES = (
    ("inspora", "Inspora", "White archive, filter pills, captioned cards"),
    ("affectui", "affectUI", "Centered headline, pill pair, quiet facts"),
    ("horizonx", "HorizonX", "Black promo bar and an oversized headline"),
    ("landdding", "Landdding", "Warm gallery, search pill, and stat strip"),
    ("bencho", "Bencho", "Centered type, one black pill, soft gray cards"),
    ("sixtyfps", "60fps", "Giant wordmark, chips, and an iOS grouped list"),
    ("boardui", "BoardUI", "Dashboard rail, KPI cards, blue primary"),
    ("transitions", "Transitions", "Prompt card, chips, and motion on change"),
)

STYLE_IDS = tuple(item[0] for item in STYLES)

STYLE_SIZES = {
    "inspora": (820, 640),
    "affectui": (620, 680),
    "horizonx": (700, 680),
    "landdding": (860, 680),
    "bencho": (720, 660),
    "sixtyfps": (520, 700),
    "boardui": (880, 640),
    "transitions": (640, 660),
}


def style_title(style_id: str) -> str:
    for key, title, _principle in STYLES:
        if key == style_id:
            return title
    return "affectUI"
