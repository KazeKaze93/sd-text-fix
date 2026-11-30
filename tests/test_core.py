"""The core on synthetic images: finding, erasing, writing, the look, and the hand-set shapes."""
import numpy as np
import pytest

import conftest as c
from text_fix import core as tf


@pytest.fixture(scope="module")
def word():
    rgb, box = c.sign()
    return rgb, box, tf.locate(rgb, *c.center(box))


# ---------------------------------------------------------------- finding

def test_find_all_finds_the_line():
    rgb, box = c.sign()
    found = tf.find_all(rgb)
    assert len(found) == 1
    cx, cy = found[0].quad.mean(axis=0)
    assert box[0] < cx < box[2] and box[1] < cy < box[3]
    assert found[0].height() == pytest.approx(box[3] - box[1], rel=0.3)


def test_find_all_two_lines_top_to_bottom():
    rgb, boxes = c.two_lines()
    found = tf.find_all(rgb)
    assert len(found) == 2
    assert found[0].quad[:, 1].mean() < found[1].quad[:, 1].mean()


def test_find_all_follows_a_slanted_line():
    rgb, _box = c.sign(angle=8)
    found = tf.find_all(rgb)
    assert len(found) == 1
    assert abs(found[0].along[1]) > 0.05  # the line runs at a slant, not level


def test_nothing_on_a_plain_wall():
    rgb = np.asarray(c.surface())
    assert tf.find_all(rgb) == []
    assert tf.locate(rgb, 320, 180) is None


@pytest.mark.parametrize("at", ["center", "left", "right"])
def test_a_click_on_heavy_letters_finds_the_line(at):
    # In heavy lettering the gaps inside the letters stand out as much as the letters; a click
    # must still find the letters (it once found nothing).
    rgb, box = c.sign()
    x = {"center": (box[0] + box[2]) // 2, "left": box[0] + 30, "right": box[2] - 30}[at]
    selection = tf.locate(rgb, x, (box[1] + box[3]) // 2)
    assert selection is not None
    assert selection.width() > 0.8 * (box[2] - box[0])


def test_extend_adds_to_a_selection():
    rgb, boxes = c.two_lines()
    first = tf.locate(rgb, *c.center(boxes[0]))
    both = tf.locate(rgb, *c.center(boxes[1]), add_to=first)
    assert both.mask.sum() > first.mask.sum()


def test_looks_like_text_rejects_one_blob():
    mask = np.zeros((300, 300), bool)
    mask[100:160, 100:160] = True
    rgb = np.zeros((300, 300, 3), np.uint8)
    assert not tf._looks_like_text(tf._selection(rgb, mask, True), 300)


# ---------------------------------------------------------------- erasing and writing

def test_erase_takes_the_letters_away(word):
    rgb, box, selection = word
    before = c.dark(rgb, box)
    after = c.dark(tf.erase(rgb, selection), box)
    assert before > 500
    assert after < 0.05 * before


def test_erase_leaves_the_rest_alone(word):
    rgb, box, selection = word
    out = tf.erase(rgb, selection)
    far = np.ones(rgb.shape[:2], bool)
    far[box[1] - 40:box[3] + 40, box[0] - 40:box[2] + 40] = False
    assert np.array_equal(out[far], rgb[far])


def test_replace_writes_where_the_old_text_was(word):
    rgb, box, selection = word
    out = tf.replace(rgb, selection, "HELLO", tf.Look(font_path=c.FONT))
    assert c.dark(out, box) > 300
    again = tf.find_all(out)
    assert len(again) == 1
    cx, cy = again[0].quad.mean(axis=0)
    assert box[0] < cx < box[2] and box[1] < cy < box[3]


def test_replace_is_the_same_every_time(word):
    rgb, _box, selection = word
    look = tf.Look(font_path=c.FONT, uneven=0.4, seed=3)
    assert np.array_equal(tf.replace(rgb, selection, "HELLO", look), tf.replace(rgb, selection, "HELLO", look))


def test_empty_text_changes_nothing(word):
    rgb, _box, selection = word
    assert np.array_equal(tf.replace(rgb, selection, "   ", tf.Look(font_path=c.FONT)), rgb)


def test_line_breaks_write_lines_one_under_another(word):
    rgb, box, selection = word
    out = tf.write(tf.erase(rgb, selection), selection, "AB\nCD", tf.Look(font_path=c.FONT, color=(0, 0, 0)))
    rows = np.nonzero((out[box[1] - 10:box[3] + 10].mean(axis=2) < 80).any(axis=1))[0]
    gaps = np.diff(rows)
    assert gaps.max() > 1  # two bands of ink with a gap between them


# ---------------------------------------------------------------- the look

def ink(out, box, color):
    """How many pixels in the box are near a color."""
    x0, y0, x1, y1 = box
    part = out[y0:y1, x0:x1].astype(np.int64)
    return int((np.abs(part - np.array(color)).sum(axis=2) < 60).sum())


def test_color_and_second_color(word):
    rgb, box, selection = word
    out = tf.replace(rgb, selection, "HELLO", tf.Look(font_path=c.FONT, color=(220, 30, 30), color2=(30, 30, 220),
                                                       split=0.0, shading=0.0))
    middle = (box[1] + box[3]) // 2
    top = (box[0], box[1] - 8, box[2], middle - 4)
    bottom = (box[0], middle + 4, box[2], box[3] + 8)
    assert ink(out, top, (220, 30, 30)) > ink(out, top, (30, 30, 220))
    assert ink(out, bottom, (30, 30, 220)) > ink(out, bottom, (220, 30, 30))


def test_outline_puts_its_color_around_the_letters(word):
    rgb, box, selection = word
    plain = tf.replace(rgb, selection, "HELLO", tf.Look(font_path=c.FONT, color=(250, 250, 250), shading=0.0))
    outlined = tf.replace(rgb, selection, "HELLO", tf.Look(font_path=c.FONT, color=(250, 250, 250), shading=0.0,
                                                           outline=0.08, outline_color=(0, 160, 0)))
    wide = (box[0] - 20, box[1] - 20, box[2] + 20, box[3] + 20)
    assert ink(outlined, wide, (0, 160, 0)) > 300
    assert ink(plain, wide, (0, 160, 0)) == 0


def test_shadow_darkens_beside_the_letters(word):
    rgb, box, selection = word
    plain = tf.replace(rgb, selection, "HELLO", tf.Look(font_path=c.FONT, color=(250, 250, 250)))
    shaded = tf.replace(rgb, selection, "HELLO", tf.Look(font_path=c.FONT, color=(250, 250, 250), shadow=1.0,
                                                         shadow_x=0.15, shadow_y=0.15, shadow_blur=0.0))
    assert c.dark(shaded, box) > c.dark(plain, box) + 200


@pytest.mark.parametrize("effect", ["embroidery", "stencil", "neon", "engraving"])
def test_each_material_changes_the_letters(word, effect):
    rgb, _box, selection = word
    look = dict(font_path=c.FONT, color=(240, 200, 60))
    plain = tf.replace(rgb, selection, "HELLO", tf.Look(**look))
    material = tf.replace(rgb, selection, "HELLO", tf.Look(effect=effect, **look))
    assert np.abs(material.astype(int) - plain.astype(int)).sum() > 10000


def test_unknown_material_is_paint():
    assert tf.Look(effect="glitter").effect == "none"


# ---------------------------------------------------------------- shapes by hand

def test_shape_round_trip(word):
    _rgb, _box, selection = word
    corners, bend = tf.shape_of(selection)
    again = tf.reshape(selection, corners, bend)
    assert np.allclose(tf.shape_of(again)[0], corners, atol=1.0)


def test_reshape_keeps_the_old_letters_to_erase(word):
    _rgb, _box, selection = word
    corners, _bend = tf.shape_of(selection)
    moved = tf.reshape(selection, corners + np.array([0.0, 60.0]), 0.0)
    assert moved.letters_height() == pytest.approx(selection.letters_height())
    assert np.array_equal(moved.mask, selection.mask)


def test_reshape_inside_out_is_refused(word):
    _rgb, _box, selection = word
    corners, _bend = tf.shape_of(selection)
    flipped = corners[[3, 2, 1, 0]]
    assert tf.reshape(selection, flipped, 0.0) is selection


def test_join_takes_two_lines_as_one_block():
    rgb, boxes = c.two_lines()
    first = tf.locate(rgb, *c.center(boxes[0]))
    second = tf.locate(rgb, *c.center(boxes[1]))
    block = tf.join([first, second])
    assert block.height() > boxes[1][3] - boxes[0][1] - 20
    assert block.letters_height() == pytest.approx(np.median([first.height(), second.height()]), rel=0.01)
    assert tf.join([first]) is first
    assert tf.join([]) is None


def test_paint_adds_to_what_is_erased(word):
    _rgb, _box, selection = word
    painted = tf.paint(selection, [([[10, 10], [60, 10]], 5)])
    assert painted.mask.sum() > selection.mask.sum()
    assert painted.mask[10, 30]


def test_text_follows_a_drawn_path(word):
    rgb, _box, selection = word
    path = [[60, 300], [320, 260], [580, 300]]
    along = tf.follow_path(selection, path)
    assert isinstance(along, tf.PathSelection)
    assert along.width() == pytest.approx(520, rel=0.05)
    out = tf.write(rgb, along, "HELLO", tf.Look(font_path=c.FONT, color=(0, 0, 0)))
    assert c.dark(out, (60, 230, 580, 330)) > 300


def test_a_short_path_is_ignored(word):
    _rgb, _box, selection = word
    assert tf.follow_path(selection, [[10, 10], [12, 10]]) is selection


def test_warp_moves_the_letters(word):
    rgb, _box, selection = word
    look = tf.Look(font_path=c.FONT, color=(0, 0, 0))
    still = tf.warp(selection, np.zeros((3, 4, 2)))
    assert still is selection
    grid = np.zeros((3, 4, 2))
    grid[:, :, 1] = 25.0
    moved = tf.warp(selection, grid)
    assert not np.array_equal(tf.write(rgb, moved, "HELLO", look), tf.write(rgb, selection, "HELLO", look))


# ---------------------------------------------------------------- fonts and masks

def test_match_fonts_puts_the_right_font_near_the_top(word):
    _rgb, _box, selection = word
    import os
    bundled = os.path.join(c.ROOT, "fonts", "bundled")
    fonts = {name[:-4]: os.path.join(bundled, name) for name in os.listdir(bundled) if name.endswith(".ttf")}
    ranked = [name for name, _distance in tf.match_fonts(selection, fonts)]
    assert "RussoOne-Regular" in ranked[:5]


def test_blend_mask_covers_old_and_new_place(word):
    rgb, box, selection = word
    corners, _bend = tf.shape_of(selection)
    moved = tf.reshape(selection, corners + np.array([0.0, 120.0]), 0.0)
    mask = tf.blend_mask(rgb.shape, moved)
    assert mask[c.center(box)[1], c.center(box)[0]]  # where the old letters were
    assert mask[c.center(box)[1] + 120, c.center(box)[0]]  # and where the new go


def test_parse_color():
    assert tf.parse_color("#ff8000") == (255, 128, 0)
    assert tf.parse_color("nonsense") is None
