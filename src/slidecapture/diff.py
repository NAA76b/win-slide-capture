"""Luma-grid change detection, ported from Granola's screen-share snapshot logic.

Fingerprint: resize to 320x176 grayscale.
Blocks: 8x8 pixels -> 40x22 grid.
A block changed if mean absolute luma difference > 16.
Motion blocks: second sample ~1s later; blocks whose diff > 8 are motion,
dilated by 2 blocks, and ignored.
If width or height changed by more than 5%, treat as changed.
Blank: fingerprint max <= 32 and (max - min) <= 1.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image

FP_W = 320
FP_H = 176
BLOCK = 8
GRID_W = FP_W // BLOCK  # 40
GRID_H = FP_H // BLOCK  # 22
CHANGE_THRESH = 16.0
MOTION_THRESH = 8.0
MOTION_DILATE = 2
SIZE_CHANGE_FRAC = 0.05
# Same slide after a name-tag or clock flicker. Distinct deck slides differed by 25+ blocks.
REPEAT_BLOCKS = 16
IGNORE_BOTTOM_ROWS = 2


def fingerprint(image: Image.Image) -> np.ndarray:
    gray = image.convert("L").resize((FP_W, FP_H), Image.Resampling.BILINEAR)
    return np.asarray(gray, dtype=np.float32)


def is_blank(fp: np.ndarray) -> bool:
    mx = float(fp.max())
    mn = float(fp.min())
    return mx <= 32 and (mx - mn) <= 1


def _block_mad(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    diff = np.abs(a - b)
    # (22, 8, 40, 8) -> mean over the 8x8 block
    blocks = diff.reshape(GRID_H, BLOCK, GRID_W, BLOCK)
    return blocks.mean(axis=(1, 3))


def _dilate(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0 or not mask.any():
        return mask
    h, w = mask.shape
    out = mask.copy()
    ys, xs = np.nonzero(mask)
    for y, x in zip(ys, xs):
        y0, y1 = max(0, y - radius), min(h, y + radius + 1)
        x0, x1 = max(0, x - radius), min(w, x + radius + 1)
        out[y0:y1, x0:x1] = True
    return out


@dataclass
class DiffResult:
    changed: bool
    changed_blocks: int
    motion_blocks: int
    reason: str


def compare(
    previous: np.ndarray,
    current: np.ndarray,
    motion_sample: np.ndarray | None = None,
    prev_size: tuple[int, int] | None = None,
    cur_size: tuple[int, int] | None = None,
) -> DiffResult:
    if prev_size and cur_size:
        pw, ph = prev_size
        cw, ch = cur_size
        if pw > 0 and ph > 0:
            if abs(cw - pw) / pw > SIZE_CHANGE_FRAC or abs(ch - ph) / ph > SIZE_CHANGE_FRAC:
                return DiffResult(True, 0, 0, "size-changed")

    mad = _block_mad(previous, current)
    changed_mask = mad > CHANGE_THRESH
    motion_mask = np.zeros_like(changed_mask, dtype=bool)
    if motion_sample is not None:
        motion_mad = _block_mad(current, motion_sample)
        motion_mask = _dilate(motion_mad > MOTION_THRESH, MOTION_DILATE)

    stable_changed = changed_mask & ~motion_mask
    n_changed = int(stable_changed.sum())
    n_motion = int((changed_mask & motion_mask).sum())
    if n_changed > 0:
        return DiffResult(True, n_changed, n_motion, "content-changed")
    if n_motion > 0:
        return DiffResult(False, 0, n_motion, "motion-only")
    return DiffResult(False, 0, 0, "unchanged")


def same_slide(
    previous: np.ndarray,
    current: np.ndarray,
    prev_size: tuple[int, int] | None = None,
    cur_size: tuple[int, int] | None = None,
) -> bool:
    """True when two frames are the same shared page, ignoring taskbar clock flicker."""
    if prev_size and cur_size:
        pw, ph = prev_size
        cw, ch = cur_size
        if pw > 0 and ph > 0:
            if abs(cw - pw) / pw > SIZE_CHANGE_FRAC or abs(ch - ph) / ph > SIZE_CHANGE_FRAC:
                return False
    mad = _block_mad(previous, current)
    if IGNORE_BOTTOM_ROWS > 0 and mad.shape[0] > IGNORE_BOTTOM_ROWS:
        mad = mad[:-IGNORE_BOTTOM_ROWS, :]
    changed = int((mad > CHANGE_THRESH).sum())
    return changed <= REPEAT_BLOCKS
