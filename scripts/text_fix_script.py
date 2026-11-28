"""A1111 / Forge / reForge: the "Text Fix" tab.

Get an image in, click the gibberish text on it, type what it should say. The old letters
are erased and the new ones are drawn in their place at once, as a preview that follows
every setting. When it looks right, the model is asked to blend the letters in with a
light inpainting pass over that spot.
"""
import os
import sys

import gradio as gr
import numpy as np
from PIL import Image

from modules import images, processing, script_callbacks, scripts, sd_samplers, shared

_BASE = scripts.basedir()
if _BASE not in sys.path:
    sys.path.append(_BASE)
# The host runs this file again on "Reload UI" but keeps imported packages. Drop ours,
# so a reload also picks up changes in text_fix/ without restarting the process.
for _name in [n for n in sys.modules if n == "text_fix" or n.startswith("text_fix.")]:
    del sys.modules[_name]

import text_fix  # noqa: E402

try:
    from modules import infotext_utils as copypaste
except ImportError:  # hosts older than A1111 1.8
    from modules import generation_parameters_copypaste as copypaste

try:
    from modules.ui_components import ToolButton
except ImportError:
    ToolButton = gr.Button

TAB = "text_fix"  # the name the host knows the tab by when images are sent to it

START = "Drop an image in, or send one from a gallery with the \U0001F524 button."
HINT = "Click the text on the middle image."
NEW, ADD, EXTEND = "New selection", "Add a line", "Extend the last line"
UNDO_STEPS = 8


def _rgb(image):
    return np.asarray(image.convert("RGB"))


def _hex(color):
    return "#%02x%02x%02x" % tuple(color)


def _prompts_of(image):
    """Prompt and negative prompt the image was generated with, when it still carries them."""
    parameters = (getattr(image, "info", None) or {}).get("parameters")
    if not parameters:
        return None, None
    try:
        found = copypaste.parse_generation_parameters(parameters)
        return found.get("Prompt"), found.get("Negative prompt")
    except Exception:
        return None, None


def _view(rgb, chosen, offered, show_found=True):
    return Image.fromarray(text_fix.preview(rgb, chosen, offered if show_found else ()))


def _jobs(chosen, text):
    """(selection, its new text) for every selected line that has text to take.

    One selected line takes the whole text; several take one line of it each, in the order
    of their numbers, and a line left empty leaves that text as it is."""
    if not chosen or not (text or "").strip():
        return []
    lines = text.split("\n") if len(chosen) > 1 else [" ".join(text.split())]
    return [(selection, line.strip()) for selection, line in zip(chosen, lines) if line.strip()]


def _look(font, color, own_color, size, fill, match_weight, weight, uneven, seed, shading, opacity, soften,
          shift_x, shift_y):
    return text_fix.Look(
        font_path=text_fix.list_fonts().get(font),
        color=None if own_color else text_fix.parse_color(color),
        size=float(size), fill=float(fill), weight=None if match_weight else float(weight),
        uneven=float(uneven), seed=int(seed), shading=float(shading), opacity=float(opacity),
        soften=float(soften), shift_x=float(shift_x), shift_y=float(shift_y))


def _draw(image, jobs, look):
    rgb = _rgb(image)
    for selection, line in jobs:
        rgb = text_fix.replace(rgb, selection, line, look)
    result = Image.fromarray(rgb)
    result.info = dict(getattr(image, "info", None) or {})
    return result


def on_find(image, show_found):
    """Look for text over the whole image. Returns (view, chosen, offered, note)."""
    if image is None:
        return None, [], [], START
    rgb = _rgb(image)
    try:
        offered = text_fix.find_all(rgb)
    except Exception as error:  # the search is a convenience: a click still works without it
        return image, [], [], "The search failed (%s). %s" % (error, HINT)
    if not offered:
        return image, [], [], "No text found by itself. %s" % HINT
    note = "Found %d (yellow). Click the one to replace. A click anywhere else looks for text there." % len(offered)
    return _view(rgb, [], offered, show_found), [], offered, note


def on_source(image, show_found, prompt, negative):
    if image is None:
        return None, [], [], START, prompt, negative
    found_prompt, found_negative = _prompts_of(image)
    return on_find(image, show_found) + (found_prompt or prompt, found_negative or negative)


def on_pick(image, chosen, offered, mode, reach, show_found, event: gr.SelectData):
    if image is None:
        return None, [], [], gr.update(), START
    rgb = _rgb(image)
    chosen = list(chosen or [])
    offered = list(offered or [])
    x, y = int(event.index[0]), int(event.index[1])
    if mode == EXTEND and chosen:
        found = text_fix.locate(rgb, x, y, reach=reach, add_to=chosen[-1])
        chosen[-1] = found
    else:
        found = next((item for item in offered if item.contains(x, y)), None) or text_fix.locate(rgb, x, y, reach=reach)
        if found is None:
            return (_view(rgb, chosen, offered, show_found), chosen, offered, gr.update(),
                    "No text found there. Click right on a letter, or raise the search area.")
        if mode == ADD:
            chosen = [item for item in chosen if not text_fix.same(item, found)] + [found]
        else:
            chosen = [found]
    if len(chosen) == 1:
        note = "Selected: %d x %d px. Type the new text: the result shows it at once." % (round(found.width()),
                                                                                         round(found.height()))
    else:
        note = "%d lines selected. Type one line of text for each, in the order of their numbers." % len(chosen)
    return _view(rgb, chosen, offered, show_found), chosen, offered, _hex(found.color), note


def on_clear(image, offered, show_found):
    if image is None:
        return None, [], START
    return _view(_rgb(image), [], offered or [], show_found), [], HINT


def on_show(image, chosen, offered, show_found):
    if image is None:
        return None
    return _view(_rgb(image), chosen or [], offered or [], show_found)


def on_draw(image, chosen, text, *look):
    """The preview: the new text drawn, not yet blended in. Cheap, runs on every change."""
    if image is None:
        return None
    jobs = _jobs(chosen, text)
    if not jobs:
        return None
    return _draw(image, jobs, _look(*look))


def _blend(image, selection, prompt, negative, strength, steps, cfg, sampler, resolution, padding):
    """A light inpainting pass over the new text: the model adds the light, the fabric
    and the soft edges, the letters keep their shape."""
    from modules.call_queue import queue_lock

    mask = Image.fromarray(text_fix.blend_mask(image.size[::-1], selection).astype(np.uint8) * 255, "L")
    with queue_lock:
        p = processing.StableDiffusionProcessingImg2Img(
            sd_model=shared.sd_model,
            outpath_samples=shared.opts.outdir_samples or shared.opts.outdir_img2img_samples,
            prompt=prompt or "",
            negative_prompt=negative or "",
            init_images=[image],
            mask=mask,
            mask_blur=int(max(2, round(0.3 * selection.height()))),
            inpainting_fill=1,  # start from what is there: the letters just drawn
            inpaint_full_res=True,
            inpaint_full_res_padding=int(padding),
            denoising_strength=float(strength),
            steps=int(steps),
            cfg_scale=float(cfg),
            sampler_name=sampler,
            width=int(resolution),
            height=int(resolution),
            seed=-1,
            do_not_save_samples=True,
            do_not_save_grid=True,
        )
        # No scripts of the page take part in this pass. reForge still reads p.scripts, so
        # it gets a runner with nothing in it rather than None.
        p.scripts = scripts.ScriptRunner()
        p.script_args = []
        shared.state.begin(job="text_fix")
        try:
            processed = processing.process_images(p)
        finally:
            shared.state.end()
            p.close()
    return processed.images[0] if processed.images else image


def on_blend(image, chosen, text, prompt, negative, strength, steps, cfg, sampler, resolution, padding, *look):
    if image is None:
        return None, START
    if not chosen:
        return None, HINT
    jobs = _jobs(chosen, text)
    if not jobs:
        return None, "Type the new text."
    result = _draw(image, jobs, _look(*look))
    try:
        for selection, _line in jobs:
            blended = _blend(result, selection, prompt, negative, strength, steps, cfg, sampler, resolution, padding)
            blended.info = result.info
            result = blended
    except Exception as error:  # the drawn text is still worth showing
        return result, "Text drawn, but the model pass failed: %s" % error
    return result, "Done: %d replaced and blended in. Save it, or use it as the image to go on." % len(jobs)


def on_again(image, result, history):
    """The result becomes the image; the image it replaces is kept for Undo."""
    if result is None:
        return gr.update(), history
    history = (list(history or []) + [image])[-UNDO_STEPS:] if image is not None else list(history or [])
    return result, history


def on_undo(history):
    history = list(history or [])
    if not history:
        return gr.update(), history
    return history[-1], history[:-1]


def on_save(result):
    if result is None:
        return "Nothing to save yet."
    opts = shared.opts
    folder = getattr(opts, "outdir_samples", "") or getattr(opts, "outdir_img2img_samples", "")         or os.path.join("outputs", "img2img-images")
    saved = images.save_image(result, folder, "", info=(getattr(result, "info", None) or {}).get("parameters"),
                              extension=getattr(opts, "samples_format", "png"), suffix="-textfix")
    path = saved[0] if isinstance(saved, (tuple, list)) else saved
    return "Saved: %s" % os.path.abspath(path or folder)


def _on_settle(component, *args, **kwargs):
    """Run when the user has finished moving a slider (or, on hosts whose sliders cannot
    tell, on every change)."""
    getattr(component, "release", component.change)(*args, **kwargs)


def on_ui_tabs():
    fonts = list(text_fix.list_fonts().keys()) or ["default"]
    default_font = "Arial Bold" if "Arial Bold" in fonts else fonts[0]
    samplers = [sampler.name for sampler in sd_samplers.samplers_for_img2img] or ["Euler a"]
    with gr.Blocks(analytics_enabled=False) as tab:
        chosen = gr.State([])   # the lines picked for replacing, in the order of their numbers
        offered = gr.State([])  # the lines the search over the whole image came up with
        history = gr.State([])  # the images "Use as the image" replaced, for Undo
        with gr.Row(elem_id="text_fix_root"):
            with gr.Column(scale=2, min_width=300, elem_id="text_fix_controls"):
                source = gr.Image(label="Image", type="pil", interactive=True, height=220, elem_id="text_fix_source")
                text = gr.Textbox(label="New text", lines=2, elem_id="text_fix_text",
                                  placeholder="Several lines selected: one line of text for each, in order")
                with gr.Row():
                    font = gr.Dropdown(label="Font", choices=fonts, value=default_font, elem_id="text_fix_font")
                    color = gr.ColorPicker(label="Color", value="#ffffff", elem_id="text_fix_color")
                own_color = gr.Checkbox(label="Keep the color of the old letters", value=True,
                                        elem_id="text_fix_own_color")
                blend = gr.Button("Blend in with the model", variant="primary", elem_id="text_fix_blend")
                with gr.Accordion("Letters", open=True, elem_id="text_fix_letters"):
                    with gr.Row():
                        size = gr.Slider(label="Size", minimum=0.5, maximum=2.0, step=0.01, value=1.0,
                                         elem_id="text_fix_size")
                        fill = gr.Slider(label="Spread to the old width", minimum=0.0, maximum=1.0, step=0.05,
                                         value=0.6, elem_id="text_fix_fill")
                    match_weight = gr.Checkbox(label="Strokes as thick as the old letters'", value=True,
                                               elem_id="text_fix_match_weight")
                    weight = gr.Slider(label="Thinner / bolder (when the box above is off)", minimum=-1.0,
                                       maximum=1.0, step=0.05, value=0.0, elem_id="text_fix_weight")
                    with gr.Row():
                        uneven = gr.Slider(label="Hand-made unevenness", minimum=0.0, maximum=1.0, step=0.05,
                                           value=0.0, elem_id="text_fix_uneven")
                        seed = gr.Slider(label="Variant", minimum=0, maximum=30, step=1, value=0,
                                         elem_id="text_fix_seed")
                with gr.Accordion("On the surface", open=True, elem_id="text_fix_surface"):
                    shading = gr.Slider(label="Light and shadow of the surface", minimum=0.0, maximum=1.0, step=0.05,
                                        value=0.6, elem_id="text_fix_shading")
                    with gr.Row():
                        opacity = gr.Slider(label="Opacity", minimum=0.3, maximum=1.0, step=0.01, value=1.0,
                                            elem_id="text_fix_opacity")
                        soften = gr.Slider(label="Soft edges, px", minimum=0.0, maximum=3.0, step=0.1, value=0.7,
                                           elem_id="text_fix_soften")
                    with gr.Row():
                        shift_x = gr.Slider(label="Move right", minimum=-2.0, maximum=2.0, step=0.02, value=0.0,
                                            elem_id="text_fix_shift_x")
                        shift_y = gr.Slider(label="Move down", minimum=-2.0, maximum=2.0, step=0.02, value=0.0,
                                            elem_id="text_fix_shift_y")
                with gr.Accordion("Model pass", open=False, elem_id="text_fix_model"):
                    strength = gr.Slider(label="Denoising strength", minimum=0.05, maximum=0.6, step=0.01, value=0.3,
                                         elem_id="text_fix_strength")
                    prompt = gr.Textbox(label="Prompt", lines=2, elem_id="text_fix_prompt",
                                        placeholder="Taken from the image when it carries one. Empty works too.")
                    negative = gr.Textbox(label="Negative prompt", lines=2, elem_id="text_fix_negative")
                    with gr.Row():
                        sampler = gr.Dropdown(label="Sampler", choices=samplers,
                                              value="Euler a" if "Euler a" in samplers else samplers[0],
                                              elem_id="text_fix_sampler")
                        steps = gr.Slider(label="Steps", minimum=4, maximum=60, step=1, value=24,
                                          elem_id="text_fix_steps")
                        cfg = gr.Slider(label="CFG", minimum=1, maximum=15, step=0.5, value=5, elem_id="text_fix_cfg")
                    with gr.Row():
                        resolution = gr.Slider(label="Working resolution", minimum=512, maximum=1536, step=64,
                                               value=1024, elem_id="text_fix_resolution")
                        padding = gr.Slider(label="Context around the text, px", minimum=16, maximum=256, step=8,
                                            value=64, elem_id="text_fix_padding")
            with gr.Column(scale=3, elem_id="text_fix_middle"):
                note = gr.Markdown(START, elem_id="text_fix_note")
                view = gr.Image(label="Click the text", type="pil", interactive=False, height=680,
                                elem_id="text_fix_view")
                mode = gr.Radio(label="A click on the image", choices=[NEW, ADD, EXTEND], value=NEW,
                                elem_id="text_fix_mode")
                with gr.Row():
                    find = gr.Button("Find text", elem_id="text_fix_find")
                    clear = gr.Button("Clear selection", elem_id="text_fix_clear")
                with gr.Row():
                    show_found = gr.Checkbox(label="Show what the search found", value=True,
                                             elem_id="text_fix_show_found")
                    reach = gr.Slider(label="Search area of a click", minimum=0.1, maximum=1.0, step=0.05, value=0.3,
                                      elem_id="text_fix_reach")
            with gr.Column(scale=3, elem_id="text_fix_right"):
                gr.Markdown("Preview of the new text. `Blend in with the model` finishes it.",
                            elem_id="text_fix_result_note")
                result = gr.Image(label="Result", type="pil", interactive=False, height=680,
                                  elem_id="text_fix_result")
                with gr.Row():
                    again = gr.Button("Use as the image", elem_id="text_fix_again")
                    undo = gr.Button("Undo", elem_id="text_fix_undo")
                    save = gr.Button("Save", elem_id="text_fix_save")

        look = [font, color, own_color, size, fill, match_weight, weight, uneven, seed, shading, opacity, soften,
                shift_x, shift_y]
        draw = dict(fn=on_draw, inputs=[source, chosen, text] + look, outputs=[result], show_progress=False)

        # Where the "send to Text Fix" buttons under the galleries put their image.
        copypaste.add_paste_fields(TAB, source, None)
        source.change(on_source, inputs=[source, show_found, prompt, negative],
                      outputs=[view, chosen, offered, note, prompt, negative], show_progress=False).then(**draw)
        find.click(on_find, inputs=[source, show_found], outputs=[view, chosen, offered, note],
                   show_progress=False).then(**draw)
        clear.click(on_clear, inputs=[source, offered, show_found], outputs=[view, chosen, note],
                    show_progress=False).then(**draw)
        show_found.change(on_show, inputs=[source, chosen, offered, show_found], outputs=[view], show_progress=False)
        view.select(on_pick, inputs=[source, chosen, offered, mode, reach, show_found],
                    outputs=[view, chosen, offered, color, note], show_progress=False).then(**draw)

        # The preview follows everything that changes how the text looks.
        for part in (text, font, color, own_color, match_weight):
            part.change(**draw)
        for part in (size, fill, weight, uneven, seed, shading, opacity, soften, shift_x, shift_y):
            _on_settle(part, **draw)
        if hasattr(color, "input"):
            # A color picked by hand is meant to be used.
            color.input(lambda: False, inputs=None, outputs=[own_color], show_progress=False)

        blend.click(on_blend,
                    inputs=[source, chosen, text, prompt, negative, strength, steps, cfg, sampler, resolution,
                            padding] + look,
                    outputs=[result, note])
        again.click(on_again, inputs=[source, result, history], outputs=[source, history], show_progress=False)
        undo.click(on_undo, inputs=[history], outputs=[source, history], show_progress=False)
        save.click(on_save, inputs=[result], outputs=[note], show_progress=False)
    return [(tab, "Text Fix", TAB)]


script_callbacks.on_ui_tabs(on_ui_tabs)


class TextFixScript(scripts.Script):
    """Puts a "send to Text Fix" button in the row of tools under the txt2img and img2img
    galleries. The host wires it up itself, the way it does its own "send to" buttons; the
    switch to the tab is switch_to_text_fix() in javascript/text_fix.js."""

    tab = None
    gallery = None
    placed = False

    def title(self):
        return "Text Fix"

    def show(self, is_img2img):
        return scripts.AlwaysVisible

    def ui(self, is_img2img):
        self.tab = "img2img" if is_img2img else "txt2img"
        return []

    def after_component(self, component, **kwargs):
        if not self.tab or self.placed:
            return
        elem_id = kwargs.get("elem_id")
        if elem_id == self.tab + "_gallery":
            self.gallery = component
        elif elem_id == self.tab + "_send_to_extras" and self.gallery is not None:
            self.placed = True
            elem_id = self.tab + "_send_to_text_fix"
            try:
                button = ToolButton("\U0001F524", elem_id=elem_id, tooltip="Send image to the Text Fix tab.")
            except TypeError:  # hosts whose buttons take no tooltip
                button = ToolButton("\U0001F524", elem_id=elem_id)
            copypaste.register_paste_params_button(copypaste.ParamBinding(
                paste_button=button, tabname=TAB, source_image_component=self.gallery))
