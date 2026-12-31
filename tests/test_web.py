"""The server's logic without a host: what the page sends is checked, the routes' answers, the
prompt cleaning, presets, the list of replacements and a whole folder."""
import os
import time

import numpy as np
import pytest
from PIL import Image

import conftest as c
from text_fix import blend_mask, web


def session_of(rgb):
    return web.new_session(Image.fromarray(rgb), "test.png")


class FakeHost(web.Host):
    """A host whose model pass brightens the blend area by the seed, so variants differ."""
    name = "a1111"

    def __init__(self, folder=None, folders=True):
        self.folder = folder
        self.folders = folders
        self.passes = []

    def can_blend(self):
        return True

    def output_folder(self):
        return self.folder

    def allows_folders(self):
        return self.folders

    def blend(self, image, selection, model):
        self.passes.append(dict(model))
        rgb = np.asarray(image).astype(np.int64)
        mask = blend_mask(rgb.shape, selection)
        rgb[mask] = (rgb[mask] + int(model.get("seed", 0)) % 50 + 1) % 256
        return Image.fromarray(rgb.astype(np.uint8))


# ---------------------------------------------------------------- what the page sends

def test_clean_look_clamps_and_falls_back():
    look = web.clean_look({"size": 99, "color": "red", "outlineColor": "#00ff00", "effect": "glitter",
                           "ownColor": 0, "seed": "7"})
    assert look["size"] == web.LIMITS["size"][1]
    assert look["color"] == web.LOOK_DEFAULTS["color"]
    assert look["outlineColor"] == "#00ff00"
    assert look["effect"] == "none"
    assert look["ownColor"] is False
    assert look["seed"] == 7


def test_clean_model_keeps_booleans_and_limits():
    model = web.clean_model({"variants": 12, "cleanPrompt": 0, "strength": "nan", "prompt": 5})
    assert model["variants"] == web.MAX_VARIANTS
    assert model["cleanPrompt"] is False
    assert model["strength"] == web.MODEL_DEFAULTS["strength"]
    assert model["prompt"] == ""


def test_clean_recipe_forms():
    assert web.clean_recipe({"found": 2}) == {"found": 2}
    assert web.clean_recipe({"at": [10.4, 20.6], "reach": 5}) == {"at": [10, 21], "reach": web.LIMITS["reach"][1]}
    assert web.clean_recipe({"nothing": 1}) is None
    assert web.clean_recipe("found") is None
    block = web.clean_recipe({"join": [{"found": 0}, {"found": 1}, {"bad": 1}]})
    assert block == {"join": [{"found": 0}, {"found": 1}]}


def test_clean_recipe_does_not_nest_blocks():
    assert web.clean_recipe({"join": [{"join": [{"found": 0}]}]}) is None


def test_clean_recipe_path_and_warp():
    grid = [[[0, 0]] * 4, [[0, -5]] * 4, [[0, 0]] * 4]
    recipe = web.clean_recipe({"found": 0, "path": [[1, 2], [30.26, 40]], "warp": grid})
    assert recipe["path"] == [[1.0, 2.0], [30.3, 40.0]]
    assert recipe["warp"][1][0] == [0.0, -5.0]
    flat = web.clean_recipe({"found": 0, "warp": [[[0, 0]] * 4] * 3})
    assert "warp" not in flat  # no move at all is no warp
    assert "warp" not in web.clean_recipe({"found": 0, "warp": [[[0, 0]] * 3] * 3})  # the wrong size


def test_clean_items_drop_the_broken():
    items = web.clean_items([{"recipe": {"found": 0}, "text": "A", "erase": 1}, {"recipe": None}, "junk"])
    assert items == [{"recipe": {"found": 0}, "text": "A", "erase": True}]


# ---------------------------------------------------------------- prompts

@pytest.mark.parametrize("prompt, kept, removed", [
    ("1boy, grey hoodie, large black text printed on hoodie, park", "1boy, grey hoodie, park",
     ["large black text printed on hoodie"]),
    ('shop, sign that says "OPEN", <lora:text_xl:0.7>, night', "shop, <lora:text_xl:0.7>, night",
     ['sign that says "OPEN"']),
    ("(masterpiece:1.2), [logo], street", "(masterpiece:1.2), street", ["logo"]),
    ("textured wall, wordless", "textured wall, wordless", []),
])
def test_clean_prompt(prompt, kept, removed):
    assert web.clean_prompt(prompt) == (kept, removed)


def test_clean_prompt_keeps_weighted_groups_balanced():
    text, removed = web.clean_prompt("storefront, (red awning, english text:1.2), masterpiece")
    assert text.count("(") == text.count(")")
    assert "awning" in text and removed == ["english text:1.2"]


def test_negative_without_text():
    assert web.negative_without_text("lowres") == "lowres, text, letters, watermark"
    assert web.negative_without_text("lowres, text, letters, watermark") == "lowres, text, letters, watermark"
    assert web.negative_without_text("") == "text, letters, watermark"


def test_model_prompts_can_be_turned_off():
    model = {"prompt": "a sign that says hi", "negative": "", "cleanPrompt": False}
    assert web.model_prompts(model) == (model, [])


# ---------------------------------------------------------------- settings and presets

def test_settings_round_trip():
    web.save_settings({"look": {"size": 1.5}, "model": {"variants": 3, "prompt": "not kept"}, "reach": 0.5,
                       "search": "looks", "readOld": False})
    settings = web.load_settings()
    assert settings["look"]["size"] == 1.5
    assert settings["model"]["variants"] == 3
    assert "prompt" not in settings["model"]
    assert settings["search"] == "looks" and settings["readOld"] is False


def test_presets_save_and_delete():
    status, answer = web.answer_presets({"name": "  Patch  yellow ", "look": {"color": "#ffcc00", "outline": 0.1}})
    assert status == 200
    assert answer["presets"]["Patch yellow"]["outline"] == 0.1
    assert web.load_presets()["Patch yellow"]["color"] == "#ffcc00"
    assert web.look_named("Patch yellow").outline == 0.1
    status, answer = web.answer_presets({"action": "delete", "name": "Patch yellow"})
    assert answer["presets"] == {}
    assert web.answer_presets({"name": " "})[0] == 400


# ---------------------------------------------------------------- the routes, on one image

def test_pick_preview_and_resolve():
    rgb, box = c.sign()
    session = session_of(rgb)
    status, picked = web.answer_pick({"session": session.id, "x": c.center(box)[0], "y": c.center(box)[1]})
    assert status == 200 and picked["selection"] is not None
    assert picked["recipe"] == {"found": 0}  # the click landed on what the search had found
    assert picked["reading"] == ""  # no reader here
    items = [{"recipe": picked["recipe"], "text": "HELLO"}]
    status, preview = web.answer_preview({"session": session.id, "items": items, "look": {}})
    assert status == 200 and not preview["empty"] and preview["count"] == 1
    assert session.result is not None
    status, resolved = web.answer_resolve({"session": session.id, "items": items})
    assert resolved["selections"][0]["width"] == picked["selection"]["width"]


def test_pick_on_a_wall_finds_nothing():
    session = session_of(np.asarray(c.surface()))
    status, picked = web.answer_pick({"session": session.id, "x": 300, "y": 150})
    assert status == 200 and picked["recipe"] is None


def test_unknown_session():
    status, answer = web.answer_preview({"session": "nope", "items": []})
    assert status == 404


def test_extending_a_block_is_refused():
    rgb, boxes = c.two_lines()
    session = session_of(rgb)
    block = {"join": [{"found": 0}, {"found": 1}]}
    status, _answer = web.answer_pick({"session": session.id, "x": 10, "y": 10, "extend": block})
    assert status == 400


def test_blend_makes_variants_and_choose_picks_one():
    rgb, box = c.sign()
    session = session_of(rgb)
    host = FakeHost()
    body = {"session": session.id, "items": [{"recipe": {"found": 0}, "text": "HELLO"}], "look": {},
            "model": {"variants": 3, "prompt": "a sign that says hi, wall", "negative": ""}}
    status, answer = web.answer_blend(body, host)
    assert status == 200 and answer["variants"] == 3 and len(set(answer["seeds"])) == 3
    assert answer["removed"] == ["a sign that says hi"]
    assert host.passes[0]["prompt"] == "wall" and "text" in host.passes[0]["negative"]
    first = np.asarray(session.result)
    status, chosen = web.answer_choose({"session": session.id, "index": 2})
    assert status == 200 and not np.array_equal(np.asarray(session.result), first)
    assert web.answer_choose({"session": session.id, "index": 9})[0] == 400
    assert web.session_png(session, "variant-1")[:4] == b"\x89PNG"


def test_blend_without_text_is_refused():
    rgb, _box = c.sign()
    session = session_of(rgb)
    body = {"session": session.id, "items": [{"recipe": {"found": 0}, "text": " "}]}
    assert web.answer_blend(body, FakeHost())[0] == 400


def test_preview_forgets_the_variants():
    rgb, _box = c.sign()
    session = session_of(rgb)
    items = [{"recipe": {"found": 0}, "text": "HELLO"}]
    web.answer_blend({"session": session.id, "items": items, "model": {"variants": 2}}, FakeHost())
    assert len(session.variants) == 2
    web.answer_preview({"session": session.id, "items": items})
    assert session.variants == []


def test_apply_and_undo():
    rgb, _box = c.sign()
    session = session_of(rgb)
    web.answer_preview({"session": session.id, "items": [{"recipe": {"found": 0}, "text": "HELLO"}]})
    status, applied = web.answer_apply({"session": session.id})
    assert status == 200 and applied["history"] == 1
    status, undone = web.answer_undo({"session": session.id})
    assert status == 200 and np.array_equal(session.rgb, rgb)


def test_match_answers_with_fonts():
    rgb, _box = c.sign()
    session = session_of(rgb)
    status, answer = web.answer_match({"session": session.id, "recipe": {"found": 0}})
    assert status == 200 and 1 <= len(answer["fonts"]) <= 5


# ---------------------------------------------------------------- a list of replacements

def test_auto_replace_goes_by_prominence():
    rgb, boxes = c.two_lines(first="GLORBNEST", second="TAV", size=56)
    out, done = web.auto_replace(rgb, "LONG", web.look_named(None))
    assert len(done) == 1
    cx, cy = done[0].quad.mean(axis=0)
    assert boxes[0][1] < cy < boxes[0][3]  # the longer, more prominent line got the first text


def test_auto_replace_dash_erases_and_empty_skips():
    rgb, boxes = c.two_lines()
    out, done = web.auto_replace(rgb, "\n-", web.look_named(None))
    assert len(done) == 1
    erased = [box for box in boxes if c.dark(out, box) < 0.05 * c.dark(rgb, box)]
    kept = [box for box in boxes if c.dark(out, box) > 0.9 * c.dark(rgb, box)]
    assert len(erased) == 1 and len(kept) == 1


def test_auto_replace_with_nothing_to_say():
    rgb, _box = c.sign()
    out, done = web.auto_replace(rgb, "\n\n", web.look_named(None))
    assert done == [] and out is rgb


# ---------------------------------------------------------------- a whole folder

def run_batch(body, host):
    status, answer = web.answer_batch(body, host)
    for _ in range(200):
        if not web.answer_batch({"action": "status"}, host)[1]["running"]:
            break
        time.sleep(0.05)
    return status, answer, web.answer_batch({"action": "status"}, host)[1]


def test_folder_refused_when_the_host_is_shared(tmp_path):
    host = FakeHost(str(tmp_path / "out"), folders=False)
    assert web.answer_batch({"action": "start", "input": str(tmp_path), "lines": "A"}, host)[0] == 403


def test_folder_checks_its_input(tmp_path):
    host = FakeHost(str(tmp_path / "out"))
    assert web.answer_batch({"action": "start", "input": str(tmp_path / "missing"), "lines": "A"}, host)[0] == 400
    assert web.answer_batch({"action": "start", "input": str(tmp_path), "lines": "A"}, host)[0] == 400  # no images
    Image.fromarray(c.sign()[0]).save(tmp_path / "a.png")
    assert web.answer_batch({"action": "start", "input": str(tmp_path), "lines": " "}, host)[0] == 400


def test_folder_writes_new_images_and_keeps_the_originals(tmp_path):
    source = tmp_path / "in"
    source.mkdir()
    rgb, _box = c.sign()
    picture = Image.fromarray(rgb)
    from PIL import PngImagePlugin
    meta = PngImagePlugin.PngInfo()
    meta.add_text("parameters", "a sign that says hi, wall\nNegative prompt: lowres\nSteps: 20, Sampler: Euler a")
    picture.save(source / "a.png", pnginfo=meta)
    Image.fromarray(np.asarray(c.surface())).save(source / "b.jpg")
    original = (source / "a.png").read_bytes()
    host = FakeHost(str(tmp_path / "out"))
    status, _answer, state = run_batch({"action": "start", "input": str(source), "lines": "HELLO", "blend": True},
                                       host)
    assert status == 200
    assert state["done"] == 2 and state["changed"] == 1 and state["failed"] == 0
    written = sorted(os.listdir(state["output"]))
    assert written == ["a.png", "b.png"]
    assert (source / "a.png").read_bytes() == original
    assert Image.open(os.path.join(state["output"], "a.png")).info["parameters"].startswith("a sign")
    assert host.passes and host.passes[0]["prompt"] == "wall"  # the image's own prompt, cleaned


def test_the_page_finds_its_files_wherever_the_extensions_lie(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # the host's folder; the extension lies in another, as with --data-dir
    whole = "/file=%s/ui/dist/assets/index.js" % web.BASE_DIR.replace(os.sep, "/").replace(" ", "%20")
    assert whole in web.ui_html()
    inside = tmp_path / "extensions" / web.EXTENSION / "ui" / "dist"
    inside.mkdir(parents=True)
    (inside / "index.html").write_text("")
    assert '"/file=extensions/%s/ui/dist/assets/index.js' % web.EXTENSION in web.ui_html()
