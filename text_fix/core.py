"""Replace gibberish text drawn inside a picture: find it, erase it, write over it.

All functions take and return RGB uint8 arrays. Nothing here knows about the host.
"""
from typing import List, Optional, Sequence, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


class Selection(object):
    """One line of text found in the image.

    mask    bool array of the image's size: the pixels of the letters
    quad    4x2 float array, the straight box around the text: top left, top right,
            bottom right, bottom left, as the text reads
    color   color of the letters (r, g, b)
    along, down   unit vectors of the box: the way the text runs, and across it
    start   where the text begins, measured along `along`
    top, bottom   polynomials of the distance from `start`: the upper and the lower edge
            of the letters, measured along `down`. Straight text gives constants, text
            that grows or shrinks gives lines, text on a bent surface gives parabolas.
    """

    def __init__(self, mask, quad, color, along, down, start, top, bottom):
        self.mask = mask
        self.quad = quad
        self.color = color
        self.along = along
        self.down = down
        self.start = start
        self.top = top
        self.bottom = bottom
        self.score = 0.0

    def width(self):
        return float(np.linalg.norm(self.quad[1] - self.quad[0]))

    def height(self):
        """The middle height of the letters."""
        steps = np.linspace(0.0, self.width(), 16)
        return float(np.median(np.polyval(self.bottom, steps) - np.polyval(self.top, steps)))

    def outline_points(self, steps=24):
        """The edge of the text's area as a closed polygon, following its bend."""
        along_steps = np.linspace(0.0, self.width(), steps)
        upper = [(self.start + s, np.polyval(self.top, s)) for s in along_steps]
        lower = [(self.start + s, np.polyval(self.bottom, s)) for s in along_steps[::-1]]
        return np.array([self.along * a + self.down * d for a, d in upper + lower], np.float64)

    def contains(self, x, y):
        polygon = np.round(self.outline_points()).astype(np.int32)
        return cv2.pointPolygonTest(polygon, (float(x), float(y)), False) >= 0


def _passes(gray, side):
    """Thin marks that stand out from what is around them, looked for four ways: light on
    dark and dark on light, at two stroke widths. Yields (kernel, light, mask)."""
    base = int(max(9, 0.03 * side)) | 1
    for kernel in (base, base * 2 + 1):
        shape = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel, kernel))
        wide = np.ones((kernel * 4 + 1, kernel * 4 + 1), np.uint8)
        for light, op in ((True, cv2.MORPH_TOPHAT), (False, cv2.MORPH_BLACKHAT)):
            response = cv2.morphologyEx(gray, op, shape)
            # A mark counts when it is strong next to the strongest thing near it.
            level = np.maximum(28.0, 0.45 * cv2.dilate(response, wide).astype(np.float32))
            yield kernel, light, response > level


def _colors(rgb, labels, count):
    """Mean color of every labelled mark, n x 3."""
    flat = labels.ravel()
    sizes = np.maximum(np.bincount(flat, minlength=count), 1).astype(np.float64)
    return np.stack([np.bincount(flat, weights=rgb[..., c].ravel(), minlength=count) / sizes for c in range(3)],
                    axis=1)


def _line_of(boxes, colors, usable, seed):
    """The letters standing in one line with the seed letter: marks of its height and its
    color, side by side. boxes: n x 4 (x, y, w, h); colors: n x 3."""
    used = ~usable
    used[seed] = True
    group = [seed]
    queue = [seed]
    right = boxes[:, 0] + boxes[:, 2]
    lower = boxes[:, 1] + boxes[:, 3]
    while queue:
        j = queue.pop()
        tall = float(np.median(boxes[group, 3]))
        x, y, w, h = boxes[j]
        gap = np.maximum(boxes[:, 0], x) - np.minimum(right, x + w)
        overlap = (np.minimum(lower, y + h) - np.maximum(boxes[:, 1], y)) / np.minimum(boxes[:, 3], h)
        alike = np.abs(colors - np.median(colors[group], axis=0)).max(axis=1) <= 45
        fits = (~used & alike & (gap <= 0.9 * tall) & (overlap >= 0.4) & (boxes[:, 3] >= 0.4 * tall)
                & (boxes[:, 3] <= 2.2 * tall) & (boxes[:, 2] <= 6 * tall))
        for i in np.nonzero(fits)[0]:
            used[i] = True
            group.append(int(i))
            queue.append(int(i))
    return group


def _contrast(gray, letters, boxes):
    """How much the letters differ from what lies around the whole line.

    This is what tells letters from the gaps between them: the gaps between light letters
    are dark marks too, and just as regular, but they have the color of the surroundings.
    """
    tall = float(np.median(boxes[:, 3]))
    x0, y0 = boxes[:, 0].min(), boxes[:, 1].min()
    x1, y1 = (boxes[:, 0] + boxes[:, 2]).max(), (boxes[:, 1] + boxes[:, 3]).max()
    inner = 0.2 * tall
    outer = inner + max(4.0, 0.6 * tall)
    height, width = gray.shape
    oy0, oy1 = int(max(0, y0 - outer)), int(min(height, y1 + outer))
    ox0, ox1 = int(max(0, x0 - outer)), int(min(width, x1 + outer))
    ring = np.ones((oy1 - oy0, ox1 - ox0), bool)
    iy0, iy1 = int(max(0, y0 - inner)) - oy0, int(min(height, y1 + inner)) - oy0
    ix0, ix1 = int(max(0, x0 - inner)) - ox0, int(min(width, x1 + inner)) - ox0
    ring[iy0:iy1, ix0:ix1] = False
    around = gray[oy0:oy1, ox0:ox1][ring]
    if not around.size:
        return 0.0
    return abs(float(np.median(gray[letters])) - float(np.median(around)))


def _fit(along, values, degree, tall):
    coeffs = np.polyfit(along, values, degree)
    off = np.abs(values - np.polyval(coeffs, along))
    keep = off <= max(1.5, 0.2 * tall)
    if not keep.all() and keep.sum() >= degree + 2:
        coeffs = np.polyfit(along[keep], values[keep], degree)
    return coeffs, keep


def _edges(centers, tops, bottoms, width):
    """Upper and lower edge of a line of letters as polynomials of the place in the line."""
    flat = (np.array([tops.min()]), np.array([bottoms.max()]))
    count = len(centers)
    if count < 3:
        return flat
    tall = float(np.median(bottoms - tops))
    degree = 2 if count >= 5 else 1
    while True:
        top, kept_top = _fit(centers, tops, degree, tall)
        bottom, kept_bottom = _fit(centers, bottoms, degree, tall)
        if degree == 2 and max(abs(top[0]), abs(bottom[0])) * width * width / 4.0 < 0.06 * tall:
            degree = 1  # no bend worth following
            continue
        break
    # Move the edges out until every letter that agreed with them lies inside.
    top = top.copy()
    bottom = bottom.copy()
    top[-1] -= max(0.0, float((np.polyval(top, centers) - tops)[kept_top].max()))
    bottom[-1] += max(0.0, float((bottoms - np.polyval(bottom, centers))[kept_bottom].max()))
    steps = np.linspace(0.0, width, 16)
    if (np.polyval(bottom, steps) - np.polyval(top, steps)).min() < 0.4 * tall:
        return flat
    return top, bottom


def _selection(rgb, mask, light, color=None):
    """A Selection from the pixels of its letters."""
    ys, xs = np.nonzero(mask)
    y0, x0 = int(ys.min()), int(xs.min())
    crop = mask[y0:ys.max() + 1, x0:xs.max() + 1]
    count, labels = cv2.connectedComponents(crop.astype(np.uint8), connectivity=8)
    points = np.stack([xs, ys], axis=1).astype(np.float64)
    which = labels[ys - y0, xs - x0]

    # The way the text runs. A line of text is long and low, so the tightest box around it
    # lies along the line; a short word gives no such hint and is taken as level.
    along = np.array([1.0, 0.0])
    (_cx, _cy), (rect_w, rect_h), _angle = rect = cv2.minAreaRect(points.astype(np.float32))
    if max(rect_w, rect_h) >= 1.8 * max(min(rect_w, rect_h), 1.0):
        box = cv2.boxPoints(rect).astype(np.float64)
        first, second = box[1] - box[0], box[2] - box[1]
        along = first if np.linalg.norm(first) >= np.linalg.norm(second) else second
        along /= max(np.linalg.norm(along), 1e-6)
        if along[0] < 0:
            along = -along
    down = np.array([-along[1], along[0]])

    a = points @ along
    d = points @ down
    start = float(a.min())
    width = float(a.max() + 1 - start)
    order = np.argsort(which, kind="stable")
    _, firsts = np.unique(which[order], return_index=True)
    a_sorted, d_sorted = a[order], d[order]
    sizes = np.diff(np.append(firsts, len(order)))
    big = sizes >= 4
    centers = (np.add.reduceat(a_sorted, firsts) / sizes - start)[big]
    tops = np.minimum.reduceat(d_sorted, firsts)[big]
    bottoms = (np.maximum.reduceat(d_sorted, firsts) + 1)[big]
    if len(centers):
        top, bottom = _edges(centers, tops, bottoms, width)
    else:
        top, bottom = np.array([d.min()]), np.array([d.max() + 1])

    corners = [(start, d.min()), (start + width, d.min()), (start + width, d.max() + 1), (start, d.max() + 1)]
    quad = np.array([along * p + down * q for p, q in corners], np.float64)
    if color is None:
        # The heart of the strokes: their edges are mixed with the background.
        ink = rgb[ys, xs]
        gray = ink @ np.array([0.299, 0.587, 0.114])
        strong = gray >= np.percentile(gray, 60) if light else gray <= np.percentile(gray, 40)
        color = tuple(int(v) for v in np.median(ink[strong], axis=0))
    return Selection(mask, quad, color, along, down, start, top, bottom)


def locate(rgb, x, y, reach=0.3, add_to=None):
    # type: (np.ndarray, int, int, float, Optional[Selection]) -> Optional[Selection]
    """Find the line of text at the clicked point. None when nothing text-like is there.

    reach is the share of the image's shorter side searched to each side of the click.
    add_to joins what is found to an earlier selection (a missed letter, a second word).
    """
    height, width = rgb.shape[:2]
    span = int(max(64, reach * min(height, width)))
    while True:
        x0, y0 = max(0, x - span), max(0, y - span)
        x1, y1 = min(width, x + span + 1), min(height, y + span + 1)
        best = _locate_in(rgb, x, y, (x0, y0, x1, y1))
        if best is None:
            return add_to
        # A line that comes close to the edge of the searched window may go on beyond it,
        # and its last letter may be cut there: look again in a larger window.
        ys, xs = np.nonzero(best[1])
        room = 1.5 * min(xs.max() - xs.min() + 1, ys.max() - ys.min() + 1)
        cut = ((x0 > 0 and xs.min() < room) or (y0 > 0 and ys.min() < room)
               or (x1 < width and xs.max() > x1 - x0 - 1 - room) or (y1 < height and ys.max() > y1 - y0 - 1 - room))
        if not cut or span >= max(height, width):
            break
        span *= 2

    full = np.zeros((height, width), bool)
    full[y0:y1, x0:x1] = best[1]
    if add_to is not None:
        return _selection(rgb, full | add_to.mask, best[2], add_to.color)
    return _selection(rgb, full, best[2])


def _locate_in(rgb, x, y, window_box):
    """The line of text at (x, y), looked for inside the window: (contrast, mask of the
    window's size, light) or None."""
    x0, y0, x1, y1 = window_box
    side = min(rgb.shape[:2])
    window = np.ascontiguousarray(rgb[y0:y1, x0:x1])
    gray = cv2.cvtColor(window, cv2.COLOR_RGB2GRAY)
    cx, cy = x - x0, y - y0

    best = None
    for kernel, light, mask in _passes(gray, side):
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
        if count < 2:
            continue
        # The letter under the click, or the nearest one within a letter's reach: a click
        # meant for a word often lands in the gap between two letters.
        near = kernel
        patch = labels[max(0, cy - near):cy + near + 1, max(0, cx - near):cx + near + 1]
        ys, xs = np.nonzero(patch)
        if not len(ys):
            continue
        oy, ox = min(cy, near), min(cx, near)
        nearest = int(np.argmin((ys - oy) ** 2 + (xs - ox) ** 2))
        seed = int(patch[ys[nearest], xs[nearest]])
        boxes = stats[:, :4].astype(np.float64)
        if boxes[seed, 2] > 0.8 * gray.shape[1] or boxes[seed, 3] > 0.8 * gray.shape[0]:
            continue  # not a letter: an edge that runs through the whole window
        usable = stats[:, cv2.CC_STAT_AREA] >= 4
        usable[0] = False
        group = _line_of(boxes, _colors(window, labels, count), usable, seed)
        letters = np.isin(labels, group)
        contrast = _contrast(gray, letters, boxes[group])
        if contrast >= 25 and (best is None or contrast > best[0] * 1.15):
            best = (contrast, letters, light)
    return best


def find_all(rgb, limit=12):
    # type: (np.ndarray, int) -> List[Selection]
    """Every line of text the picture seems to hold, top to bottom.

    Without a click to start from, a line has to look like text by itself: at least three
    marks of one height and one color in a row, clearly unlike what surrounds them. Short
    or faint text is missed, and now and then a row of buttons or rivets is taken for text.
    """
    height, width = rgb.shape[:2]
    side = min(height, width)
    gray = cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2GRAY)
    found = []
    for _kernel, light, mask in _passes(gray, side):
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
        boxes = stats[:, :4].astype(np.float64)
        area = stats[:, cv2.CC_STAT_AREA]
        usable = ((area >= 12) & (boxes[:, 3] >= 7) & (boxes[:, 3] <= 0.3 * side) & (boxes[:, 2] <= 0.5 * side))
        usable[0] = False
        if usable.sum() > 1500:  # a very busy picture: the larger marks only
            usable &= area >= np.sort(area[usable])[-1500]
        taken = np.zeros(count, bool)
        colors = _colors(rgb, labels, count)
        for seed in np.nonzero(usable)[0][np.argsort(boxes[usable, 0])]:
            if taken[seed]:
                continue
            group = _line_of(boxes, colors, usable & ~taken, int(seed))
            taken[group] = True
            if len(group) < 3:
                continue
            mine = boxes[group]
            tall = float(np.median(mine[:, 3]))
            if np.std(mine[:, 3]) > 0.35 * tall:
                continue
            x0, y0 = int(mine[:, 0].min()), int(mine[:, 1].min())
            x1, y1 = int((mine[:, 0] + mine[:, 2]).max()), int((mine[:, 1] + mine[:, 3]).max())
            if (x1 - x0) < 1.5 * (y1 - y0):
                continue
            letters = np.isin(labels[y0:y1, x0:x1], group)
            cover = letters.mean()
            if not 0.08 <= cover <= 0.75:
                continue
            solid = float(np.mean(area[group] / (mine[:, 2] * mine[:, 3])))
            if solid > 0.85:
                continue  # blocks, not letters
            full = np.zeros((height, width), bool)
            full[y0:y1, x0:x1] = letters
            contrast = _contrast(gray, full, mine)
            if contrast < 45:
                continue
            selection = _selection(rgb, full, light)
            selection.score = contrast * np.sqrt(len(group))
            found.append(selection)

    # The same line is found more than once, by different passes: the best of each stays.
    found.sort(key=lambda item: -item.score)
    kept = []
    for selection in found:
        center = selection.quad.mean(axis=0)
        if any(other.contains(center[0], center[1]) or selection.contains(*other.quad.mean(axis=0))
               for other in kept):
            continue
        kept.append(selection)
        if len(kept) >= limit:
            break
    kept.sort(key=lambda item: (item.quad[:, 1].mean(), item.quad[:, 0].mean()))
    return kept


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


DRAWN = 4  # the text is drawn this many times larger than it ends up: smooth edges
KEPT = 2   # and kept this many times larger until it is bent into place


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
    """Draw `text` where the old text was: same place, size, slant, bend and color."""
    text = text.strip()
    if not text:
        return rgb
    wide = max(2, int(round(selection.width())))
    tall = max(2, int(round(selection.height())))
    tile = _text_tile(text, font_path, tall * DRAWN, wide * DRAWN)
    tile = cv2.resize(tile, (wide * KEPT, tall * KEPT), interpolation=cv2.INTER_AREA)

    # For every pixel near the text: where in the flat tile it takes its value from.
    outline = selection.outline_points()
    x0, y0 = np.floor(outline.min(axis=0)).astype(int) - 2
    x1, y1 = np.ceil(outline.max(axis=0)).astype(int) + 3
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(rgb.shape[1], x1), min(rgb.shape[0], y1)
    if x1 <= x0 or y1 <= y0:
        return rgb
    xs, ys = np.meshgrid(np.arange(x0, x1, dtype=np.float64) + 0.5, np.arange(y0, y1, dtype=np.float64) + 0.5)
    a = xs * selection.along[0] + ys * selection.along[1] - selection.start
    d = xs * selection.down[0] + ys * selection.down[1]
    upper = np.polyval(selection.top, a)
    lower = np.polyval(selection.bottom, a)
    v = (d - upper) / np.maximum(lower - upper, 1.0) * tall
    alpha = cv2.remap(tile, (a * KEPT - 0.5).astype(np.float32), (v * KEPT - 0.5).astype(np.float32),
                      cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    alpha = (alpha.astype(np.float32) / 255.0)[..., None]
    ink = np.array(color if color is not None else selection.color, np.float32)
    out = rgb.copy()
    out[y0:y1, x0:x1] = np.clip(rgb[y0:y1, x0:x1].astype(np.float32) * (1.0 - alpha) + ink * alpha, 0, 255)
    return out


def replace(rgb, selection, text, font_path, color=None):
    # type: (np.ndarray, Selection, str, Optional[str], Optional[Tuple[int, int, int]]) -> np.ndarray
    return write(erase(rgb, selection), selection, text, font_path, color)


def blend_mask(shape, selection):
    """The area handed to the model to blend the new text in: the text with a margin."""
    mask = np.zeros(shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.round(selection.outline_points()).astype(np.int32)], 255)
    grow = int(max(3, round(0.6 * selection.height())))
    mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow + 1, 2 * grow + 1)))
    return mask > 0


def outline(rgb, selection, color=(0, 255, 120), number=None):
    """The image with the selection's edge drawn on it, and its number when given."""
    out = np.ascontiguousarray(rgb).copy()
    thick = max(1, int(round(min(rgb.shape[:2]) / 500.0)))
    cv2.polylines(out, [np.round(selection.outline_points()).astype(np.int32)], True, color, thick, cv2.LINE_AA)
    if number is not None:
        scale = max(0.45, min(rgb.shape[:2]) / 1100.0)
        x, y = selection.quad[0]
        spot = (int(max(2, x)), int(max(14 * scale * 2, y - 4)))
        cv2.putText(out, str(number), spot, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), thick * 3 + 1, cv2.LINE_AA)
        cv2.putText(out, str(number), spot, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick + 1, cv2.LINE_AA)
    return out


def same(first, second):
    """Whether two selections are of the same text. The host may hand back copies of the
    objects it was given, so they are told apart by where they lie."""
    return np.array_equal(first.quad, second.quad)


def preview(rgb, chosen, offered=()):
    # type: (np.ndarray, Sequence[Selection], Sequence[Selection]) -> np.ndarray
    """The image with what was found (yellow) and what is chosen (green, numbered)."""
    out = rgb
    for selection in offered:
        if not any(same(selection, other) for other in chosen):
            out = outline(out, selection, color=(255, 210, 0))
    for index, selection in enumerate(chosen):
        out = outline(out, selection, number=index + 1)
    return out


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
