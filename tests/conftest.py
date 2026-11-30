"""Shared helpers: synthetic images with text drawn in a bundled font, so the tests run the same
on every system, and a sandbox for the files the server keeps (settings, presets)."""
import os
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

FONT = os.path.join(ROOT, "fonts", "bundled", "RussoOne-Regular.ttf")
SURFACE = (205, 196, 180)
INK = (40, 32, 30)


def surface(width=640, height=360, seed=1, color=SURFACE):
    """A plain wall with a little grain, as generated images have."""
    rng = np.random.RandomState(seed)
    grain = rng.normal(0, 4, (height, width, 1))
    rgb = np.clip(np.array(color, np.float64)[None, None] + grain, 0, 255).astype(np.uint8)
    return Image.fromarray(rgb).filter(ImageFilter.GaussianBlur(0.6))


def sign(text="GLORBNEST", size=72, at=(60, 120), width=640, height=360, ink=INK, font=FONT, seed=1, angle=0.0):
    """An image with one line of text on a wall. Returns (rgb array, box of the text as
    (x0, y0, x1, y1) before any rotation)."""
    picture = surface(width, height, seed)
    face = ImageFont.truetype(font, size)
    draw = ImageDraw.Draw(picture)
    draw.text(at, text, font=face, fill=ink)
    box = draw.textbbox(at, text, font=face)
    if angle:
        picture = picture.rotate(angle, resample=Image.BICUBIC, center=((box[0] + box[2]) / 2, (box[1] + box[3]) / 2),
                                 fillcolor=SURFACE)
    picture = picture.filter(ImageFilter.GaussianBlur(0.7))
    return np.asarray(picture).copy(), box


def two_lines(first="GLORBNEST", second="TAVERNIK", size=56):
    """An image with two lines, one under the other."""
    picture = surface(640, 400)
    face = ImageFont.truetype(FONT, size)
    draw = ImageDraw.Draw(picture)
    draw.text((80, 90), first, font=face, fill=INK)
    draw.text((80, 200), second, font=face, fill=INK)
    boxes = [draw.textbbox((80, 90), first, font=face), draw.textbbox((80, 200), second, font=face)]
    return np.asarray(picture.filter(ImageFilter.GaussianBlur(0.7))).copy(), boxes


def center(box):
    return int((box[0] + box[2]) / 2), int((box[1] + box[3]) / 2)


def dark(rgb, box=None, level=110):
    """How many pixels are darker than `level`, in the whole image or inside a box."""
    gray = rgb.astype(np.float64).mean(axis=2)
    if box is not None:
        x0, y0, x1, y1 = [int(v) for v in box]
        gray = gray[y0:y1, x0:x1]
    return int((gray < level).sum())


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    """The server's kept files go to a temporary folder, never to the user's own."""
    from text_fix import neural, web
    monkeypatch.setattr(web, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    monkeypatch.setattr(web, "PRESETS_FILE", str(tmp_path / "presets.json"))
    monkeypatch.setattr(neural, "_model_dir", str(tmp_path / "no-models"))
    with web._lock:
        web._sessions.clear()
    yield tmp_path
