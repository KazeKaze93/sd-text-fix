"""Replace gibberish text drawn inside a picture: find it from a click, erase it, write over it.

All functions take and return RGB uint8 arrays. Nothing here knows about the host.
"""
from typing import List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


class Selection(object):
    """The text found in the image.

    mask   bool array of the image's size: the pixels of the letters
    quad   4x2 float array, the box around the text: top left, top right, bottom right,
           bottom left, as the text reads
    color  median color of the letters (r, g, b)
    """

    def __init__(self, mask, quad, color):
        self.mask = mask
        self.quad = quad
        self.color = color

    def height(self):
        return float(np.linalg.norm(self.quad[3] - self.quad[0]))

    def width(self):
        return float(np.linalg.norm(self.quad[1] - self.quad[0]))


def _strokes(gray, x, y, kernel):
    """Thin marks that stand out from what is around them, near (x, y).

    Returns (mask, response). Light text on dark and dark text on light are both tried.
    Between thin light letters the dark gaps stand out just as much as the letters do, so
    the choice is made by thickness: letters are the thinner of the two.
    """
    shape = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel, kernel))
    reach = kernel * 4
    best = None
    for op in (cv2.MORPH_TOPHAT, cv2.MORPH_BLACKHAT):
        response = cv2.morphologyEx(gray, op, shape)
        window = response[max(0, y - reach):y + reach + 1, max(0, x - reach):x + reach + 1]
        level, _ = cv2.threshold(window, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        mask = response > max(level, 24.0)
        near = mask[max(0, y - kernel):y + kernel + 1, max(0, x - kernel):x + kernel + 1]
        if near.mean() < 0.01:
            continue
        depth = cv2.distanceTransform(np.ascontiguousarray(near, np.uint8), cv2.DIST_L2, 3)
        thickness = float(depth[near].mean())
        if best is None or thickness < best[0]:
            best = (thickness, mask, response)
    if best is None:
        return np.zeros(gray.shape, bool), np.zeros(gray.shape, np.uint8)
    return best[1], best[2]


def _gap(a, b):
    """Horizontal gap between two boxes (x, y, w, h) and the share of the lower one's
    height that they overlap vertically."""
    gap = max(a[0], b[0]) - min(a[0] + a[2], b[0] + b[2])
    top = max(a[1], b[1])
    bottom = min(a[1] + a[3], b[1] + b[3])
    return gap, (bottom - top) / float(min(a[3], b[3]))


def _line_of(labels, stats, seed):
    """The letters standing in one line with the seed letter."""
    count = stats.shape[0]
    boxes = [tuple(int(v) for v in stats[i, :4]) for i in range(count)]
    group = [seed]
    left = [i for i in range(1, count) if i != seed and stats[i, cv2.CC_STAT_AREA] >= 4]
    grown = True
    while grown:
        grown = False
        tall = float(np.median([boxes[i][3] for i in group]))
        for i in list(left):
            box = boxes[i]
            if not (0.4 * tall <= box[3] <= 2.2 * tall) or box[2] > 6 * tall:
                continue
            for j in group:
                gap, overlap = _gap(box, boxes[j])
                if gap <= 0.9 * tall and overlap >= 0.4:
                    group.append(i)
                    left.remove(i)
                    grown = True
                    break
    return group


def _quad(points, centers):
    """The box around the points, turned the way the text runs.

    A line of text is long and low, so the tightest box around it lies along the line.
    A short word gives no such hint: there the line through the letter centers is used.
    """
    (_cx, _cy), (rect_w, rect_h), _angle = rect = cv2.minAreaRect(points.astype(np.float32))
    if max(rect_w, rect_h) >= 1.8 * max(min(rect_w, rect_h), 1.0):
        box = cv2.boxPoints(rect).astype(np.float64)
        first, second = box[1] - box[0], box[2] - box[1]
        along = first if np.linalg.norm(first) >= np.linalg.norm(second) else second
    elif len(centers) >= 3:
        vx, vy, _, _ = cv2.fitLine(np.asarray(centers, np.float32), cv2.DIST_L2, 0, 0.01, 0.01).ravel()
        along = np.array([vx, vy], np.float64)
    elif len(centers) == 2:
        along = np.asarray(centers[1], np.float64) - np.asarray(centers[0], np.float64)
    else:
        along = np.array([1.0, 0.0])
    along /= max(np.linalg.norm(along), 1e-6)
    if along[0] < 0:
        along = -along
    down = np.array([-along[1], along[0]])
    a = points @ along
    d = points @ down
    corners = [(a.min(), d.min()), (a.max() + 1, d.min()), (a.max() + 1, d.max() + 1), (a.min(), d.max() + 1)]
    return np.array([along * p + down * q for p, q in corners], np.float64)


def locate(rgb, x, y, reach=0.3, add_to=None):
    # type: (np.ndarray, int, int, float, Optional[Selection]) -> Optional[Selection]
    """Find the line of text at the clicked point. None when nothing text-like is there.

    reach is the share of the image's shorter side searched to each side of the click.
    add_to joins the new line to an earlier selection (a second word, a missed letter).
    """
    height, width = rgb.shape[:2]
    side = min(height, width)
    span = int(max(64, reach * side))
    x0, y0 = max(0, x - span), max(0, y - span)
    x1, y1 = min(width, x + span + 1), min(height, y + span + 1)
    gray = cv2.cvtColor(np.ascontiguousarray(rgb[y0:y1, x0:x1]), cv2.COLOR_RGB2GRAY)
    cx, cy = x - x0, y - y0

    found = None
    base = int(max(9, 0.03 * side)) | 1
    for kernel in (base, base * 2 + 1):
        mask, response = _strokes(gray, cx, cy, kernel)
        count, labels, stats, centers = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
        if count < 2:
            continue
        # The letter under the click, or the nearest one within a letter's reach.
        near = max(6, kernel // 2)
        patch = labels[max(0, cy - near):cy + near + 1, max(0, cx - near):cx + near + 1]
        ys, xs = np.nonzero(patch)
        if not len(ys):
            continue
        oy, ox = min(cy, near), min(cx, near)
        nearest = int(np.argmin((ys - oy) ** 2 + (xs - ox) ** 2))
        seed = int(patch[ys[nearest], xs[nearest]])
        box = stats[seed]
        if box[cv2.CC_STAT_WIDTH] > 0.8 * gray.shape[1] or box[cv2.CC_STAT_HEIGHT] > 0.8 * gray.shape[0]:
            continue  # not a letter: an edge that runs through the whole window
        group = _line_of(labels, stats, seed)
        found = (np.isin(labels, group), response, [tuple(centers[i]) for i in group])
        break
    if found is None:
        return add_to

    letters, response, centers = found
    full = np.zeros((height, width), bool)
    full[y0:y1, x0:x1] = letters
    centers = [(cx_ + x0, cy_ + y0) for cx_, cy_ in centers]
    strong = letters & (response >= np.percentile(response[letters], 75))
    color = tuple(int(v) for v in np.median(rgb[y0:y1, x0:x1][strong], axis=0))
    if add_to is not None:
        full |= add_to.mask
        lys, lxs = np.nonzero(add_to.mask)
        centers = centers + [(float(lxs.min()), float(lys.mean())), (float(lxs.max()), float(lys.mean()))]
        color = add_to.color
    ys, xs = np.nonzero(full)
    points = np.stack([xs, ys], axis=1).astype(np.float64)
    return Selection(full, _quad(points, centers), color)


def _polygon_mask(shape, quad, grow=0.0):
    """The quad as a bool mask, pushed out from its center by `grow` pixels."""
    quad = np.asarray(quad, np.float64)
    if grow:
        center = quad.mean(axis=0)
        offsets = quad - center
        lengths = np.maximum(np.linalg.norm(offsets, axis=1, keepdims=True), 1e-6)
        quad = center + offsets * (1.0 + grow / lengths)
    mask = np.zeros(shape[:2], np.uint8)
    cv2.fillConvexPoly(mask, np.round(quad).astype(np.int32), 255)
    return mask > 0


def erase(rgb, selection):
    # type: (np.ndarray, Selection) -> np.ndarray
    """Paint the letters over with what surrounds them."""
    tall = selection.height()
    grow = int(max(2, round(0.12 * tall)))
    mask = selection.mask.astype(np.uint8)
    mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1)))
    ys, xs = np.nonzero(mask)
    pad = grow * 6 + 8
    y0, y1 = max(0, ys.min() - pad), min(rgb.shape[0], ys.max() + pad + 1)
    x0, x1 = max(0, xs.min() - pad), min(rgb.shape[1], xs.max() + pad + 1)
    out = rgb.copy()
    out[y0:y1, x0:x1] = cv2.inpaint(np.ascontiguousarray(rgb[y0:y1, x0:x1]), mask[y0:y1, x0:x1] * 255,
                                    max(3, grow), cv2.INPAINT_TELEA)
    return out


SCALE = 4  # the text is drawn this many times larger, then brought down: smooth edges


def _text_tile(text, font_path, tall, wide):
    """The text as a gray tile `tall` x `wide`: letters as tall as the old ones, squeezed
    when the words are longer than the old text, centered when they are shorter."""
    size = max(8, int(tall * 1.4))
    try:
        font = ImageFont.truetype(font_path, size) if font_path else ImageFont.load_default(size)
    except (OSError, IOError, TypeError):
        font = ImageFont.load_default()
    left, top, right, bottom = font.getbbox(text)
    canvas = Image.new("L", (max(1, right - left) + 8, max(1, bottom - top) + 8), 0)
    ImageDraw.Draw(canvas).text((4 - left, 4 - top), text, fill=255, font=font)
    box = canvas.getbbox()
    if box is None:
        return np.zeros((tall, wide), np.uint8)
    glyphs = canvas.crop(box)
    new_wide = glyphs.width * tall / float(glyphs.height)
    new_tall = tall
    if new_wide > wide:
        squeeze = max(0.7, wide / new_wide)  # narrower letters first, smaller ones after that
        new_wide *= squeeze
        if new_wide > wide:
            new_tall = int(round(tall * wide / new_wide))
            new_wide = wide
    elif new_wide < wide:
        new_wide = min(wide, new_wide * 1.15)
    new_wide = max(1, int(round(new_wide)))
    new_tall = max(1, new_tall)
    glyphs = glyphs.resize((new_wide, new_tall), Image.LANCZOS)
    tile = Image.new("L", (wide, tall), 0)
    tile.paste(glyphs, ((wide - new_wide) // 2, (tall - new_tall) // 2))
    return np.asarray(tile)


def write(rgb, selection, text, font_path, color=None):
    # type: (np.ndarray, Selection, str, Optional[str], Optional[Tuple[int, int, int]]) -> np.ndarray
    """Draw `text` into the selection's box, in the color of the old letters."""
    text = text.strip()
    if not text:
        return rgb
    wide = max(2, int(round(selection.width())))
    tall = max(2, int(round(selection.height())))
    tile = _text_tile(text, font_path, tall * SCALE, wide * SCALE)
    tile = cv2.resize(tile, (wide, tall), interpolation=cv2.INTER_AREA)
    corners = np.array([[0, 0], [wide, 0], [wide, tall], [0, tall]], np.float32)
    matrix = cv2.getPerspectiveTransform(corners, selection.quad.astype(np.float32))
    alpha = cv2.warpPerspective(tile, matrix, (rgb.shape[1], rgb.shape[0]), flags=cv2.INTER_LINEAR)
    alpha = (alpha.astype(np.float32) / 255.0)[..., None]
    ink = np.array(color if color is not None else selection.color, np.float32)
    return np.clip(rgb.astype(np.float32) * (1.0 - alpha) + ink * alpha, 0, 255).astype(np.uint8)


def blend_mask(shape, selection):
    """The area handed to the model to blend the new text in: the box with a margin."""
    return _polygon_mask(shape, selection.quad, grow=0.6 * selection.height())


def outline(rgb, selection, color=(0, 255, 120)):
    """The image with the selection's box drawn on it, for the preview."""
    out = rgb.copy()
    thick = max(1, int(round(min(rgb.shape[:2]) / 500.0)))
    cv2.polylines(out, [np.round(selection.quad).astype(np.int32)], True, color, thick, cv2.LINE_AA)
    return out


def replace(rgb, selection, text, font_path, color=None):
    # type: (np.ndarray, Selection, str, Optional[str], Optional[Tuple[int, int, int]]) -> np.ndarray
    return write(erase(rgb, selection), selection, text, font_path, color)


def parse_color(value):
    # type: (str) -> Optional[Tuple[int, int, int]]
    """"#rrggbb" or "rgb(r, g, b)" / "rgba(...)" as the host's color picker gives it."""
    value = (value or "").strip()
    if value.startswith("#") and len(value) == 7:
        try:
            return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
        except ValueError:
            return None
    if value.startswith("rgb"):
        parts = value[value.find("(") + 1:value.rfind(")")].split(",")  # type: List[str]
        try:
            return tuple(int(round(float(part))) for part in parts[:3])
        except ValueError:
            return None
    return None
