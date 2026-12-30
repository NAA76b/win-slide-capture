"""Synthetic tests for the luma-grid diff. Run: python -m pytest -q tests/test_diff.py"""
from PIL import Image, ImageDraw

from slidecapture.diff import compare, fingerprint, is_blank, same_slide


def solid(color, size=(1280, 720)):
    return Image.new("RGB", size, color)


def slide(label, bg=(240, 240, 240), box=None):
    im = Image.new("RGB", (1280, 720), bg)
    d = ImageDraw.Draw(im)
    d.rectangle((80, 60, 1200, 160), fill=(30, 60, 140))
    d.text((110, 90), label, fill=(255, 255, 255))
    if box:
        d.rectangle(box, fill=(200, 40, 40))
    return im


def test_identical_unchanged():
    a = fingerprint(slide("Agenda"))
    r = compare(a, a.copy())
    assert r.changed is False
    assert r.reason == "unchanged"


def test_new_slide_changed():
    a = fingerprint(slide("Agenda"))
    b = fingerprint(slide("Budget", bg=(20, 20, 20)))
    r = compare(a, b)
    assert r.changed is True
    assert r.reason == "content-changed"


def test_small_cursor_ignored_as_motion():
    base = slide("Agenda")
    moved = base.copy()
    d = ImageDraw.Draw(moved)
    # small moving blob, like a cursor or presenter tile edge
    d.rectangle((600, 400, 640, 440), fill=(0, 0, 0))
    later = base.copy()
    d2 = ImageDraw.Draw(later)
    d2.rectangle((700, 430, 740, 470), fill=(0, 0, 0))
    r = compare(fingerprint(base), fingerprint(moved), fingerprint(later))
    assert r.changed is False, r
    assert r.reason == "motion-only"


def test_real_slide_change_survives_motion_check():
    a = slide("Agenda")
    b = slide("Results", bg=(15, 80, 40))
    # second sample is the same new slide, so motion mask stays empty
    r = compare(fingerprint(a), fingerprint(b), fingerprint(b.copy()))
    assert r.changed is True
    assert r.reason == "content-changed"


def test_blank_black():
    fp = fingerprint(solid((0, 0, 0)))
    assert is_blank(fp) is True


def test_not_blank_slide():
    assert is_blank(fingerprint(slide("Agenda"))) is False


def test_size_change():
    a = fingerprint(slide("Agenda"))
    r = compare(a, a.copy(), prev_size=(1280, 720), cur_size=(1280, 900))
    assert r.changed is True
    assert r.reason == "size-changed"


def test_tiny_size_change_ignored():
    a = fingerprint(slide("Agenda"))
    r = compare(a, a.copy(), prev_size=(1280, 720), cur_size=(1290, 725))
    assert r.changed is False


def test_same_slide_ignores_small_flicker_and_rejects_a_new_page():
    base = slide("Agenda")
    flicker = base.copy()
    draw = ImageDraw.Draw(flicker)
    draw.rectangle((40, 640, 180, 680), fill=(10, 10, 10))
    other = slide("Budget", bg=(20, 20, 20))
    assert same_slide(fingerprint(base), fingerprint(flicker), base.size, flicker.size) is True
    assert same_slide(fingerprint(base), fingerprint(other), base.size, other.size) is False
