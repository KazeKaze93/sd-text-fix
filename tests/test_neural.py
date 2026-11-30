"""The neural detector and reader. Without its models (as on CI) only the fallback is tested;
with them (TEXT_FIX_MODELS, or a WebUI's models/text_fix next to this extension) the real thing."""
import os

import numpy as np
import pytest

import conftest as c
from text_fix import neural, web


def models_folder():
    given = os.environ.get("TEXT_FIX_MODELS")
    if given:
        return given
    # The extension inside a WebUI: <webui>/extensions/sd-text-fix -> <webui>/models/text_fix
    return os.path.join(os.path.dirname(os.path.dirname(c.ROOT)), "models", "text_fix")


@pytest.fixture
def models(monkeypatch):
    folder = models_folder()
    monkeypatch.setattr(neural, "_model_dir", folder)
    if not (neural.available() and neural.ready("light")):
        pytest.skip("the detector's models are not here")
    return folder


def test_without_models_the_search_goes_by_looks():
    assert not neural.ready("light") and not neural.ready("full")
    assert web.search_in_use("light") == "looks"
    rgb, _box = c.sign()
    assert len(web.find_text(rgb)) == 1


def test_models_state_tells_what_is_missing():
    state = web.models_state()
    light = sum(neural.MODELS[name][2] for name in neural.NEEDS["light"])
    assert state["missing"]["light"] == light
    assert state["inUse"] == "looks"


def test_unknown_detector_is_refused():
    assert web.answer_models({"action": "download", "choice": "huge"}, web.Host())[0] == 400


def test_a_half_downloaded_file_does_not_count(tmp_path, monkeypatch):
    monkeypatch.setattr(neural, "_model_dir", str(tmp_path))
    with open(neural.path_of("dict"), "wb") as handle:
        handle.write(b"x" * 10)  # the wrong size
    assert not neural.present("dict")


def test_detector_finds_and_reads_the_line(models):
    rgb, box = c.sign(text="HELLO WORLD", size=64)
    boxes = neural.detect(rgb, "light")
    assert boxes
    readings = [text for text, _sure in neural.read(rgb, [quad for quad, _score in boxes])]
    assert any("HELLO" in text.upper() for text in readings)


def test_find_gives_selections_with_their_reading(models):
    rgb, box = c.sign(text="HELLO WORLD", size=64)
    found = neural.find(rgb, "light")
    assert len(found) >= 1
    assert "HELLO" in " ".join(selection.reading.upper() for selection in found)
    cx, cy = found[0].quad.mean(axis=0)
    assert box[0] - 20 < cx < box[2] + 20 and box[1] - 20 < cy < box[3] + 20


def test_detector_leaves_a_plain_wall_alone(models):
    assert neural.find(np.asarray(c.surface()), "light") == []


def test_pick_puts_the_reading_into_the_answer(models):
    from PIL import Image
    web.save_settings({"search": "light", "readOld": True})
    rgb, box = c.sign(text="HELLO WORLD", size=64)
    session = web.new_session(Image.fromarray(rgb), "t.png")
    status, picked = web.answer_pick({"session": session.id, "x": c.center(box)[0], "y": c.center(box)[1]})
    assert status == 200 and "HELLO" in picked["reading"].upper()
    web.save_settings({"search": "light", "readOld": False})
    session = web.new_session(Image.fromarray(rgb), "t.png")
    assert web.answer_pick({"session": session.id, "x": c.center(box)[0], "y": c.center(box)[1]})[1]["reading"] == ""
