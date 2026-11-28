"""A1111 / Forge / reForge: the "Text Fix" tab.

Drop an image in, click the gibberish text on it, type what it should say. The old letters
are erased, the new ones are drawn in their place, and the model can then be asked to
blend them in with a light inpainting pass over that spot.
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

HINT = "Click the text in the middle image."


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
        try:
            from modules.infotext_utils import parse_generation_parameters
        except ImportError:  # hosts older than A1111 1.8
            from modules.generation_parameters_copypaste import parse_generation_parameters
        found = parse_generation_parameters(parameters)
        return found.get("Prompt"), found.get("Negative prompt")
    except Exception:
        return None, None


NEW, ADD, EXTEND = "New selection", "Add a line", "Extend the last line"


def _view(rgb, chosen, offered):
    return Image.fromarray(text_fix.preview(rgb, chosen, offered))


def on_find(image):
    """Look for text over the whole image. Returns (view, chosen, offered, note)."""
    if image is None:
        return None, [], [], ""
    rgb = _rgb(image)
    try:
        offered = text_fix.find_all(rgb)
    except Exception as error:  # the search is a convenience: a click still works without it
        return image, [], [], "The search failed (%s). %s" % (error, HINT)
    if not offered:
        return image, [], [], "No text found by itself. %s" % HINT
    note = "Found %d (yellow). Click the ones to replace; a click anywhere else looks for text there." % len(offered)
    return _view(rgb, [], offered), [], offered, note


def on_source(image, prompt, negative):
    if image is None:
        return None, [], [], "", prompt, negative
    found_prompt, found_negative = _prompts_of(image)
    return on_find(image) + (found_prompt or prompt, found_negative or negative)


def on_pick(image, chosen, offered, mode, reach, event: gr.SelectData):
    if image is None:
        return None, [], [], gr.update(), ""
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
            return (_view(rgb, chosen, offered), chosen, offered, gr.update(),
                    "No text found there. Click right on a letter, or raise the search area.")
        if mode == ADD:
            chosen = [item for item in chosen if not text_fix.same(item, found)] + [found]
        else:
            chosen = [found]
    if len(chosen) == 1:
        note = "Selected: %d x %d px. Type the new text and press Replace." % (round(found.width()),
                                                                               round(found.height()))
    else:
        note = "%d lines selected. Type one line of new text for each, in the order of their numbers." % len(chosen)
    return _view(rgb, chosen, offered), chosen, offered, _hex(found.color), note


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


def on_replace(image, chosen, text, font, color, own_color, blend, prompt, negative, strength, steps, cfg, sampler,
               resolution, padding):
    if image is None:
        return None, "Drop an image in first."
    if not chosen:
        return None, HINT
    if not (text or "").strip():
        return None, "Type the new text."
    # One selected line takes the whole text; several take one line of it each, in order,
    # and a line left empty leaves that text as it is.
    lines = text.split("\n") if len(chosen) > 1 else [" ".join(text.split())]
    jobs = [(selection, line.strip()) for selection, line in zip(chosen, lines) if line.strip()]
    if not jobs:
        return None, "Type the new text."
    font_path = text_fix.list_fonts().get(font)
    picked = None if own_color else text_fix.parse_color(color)
    rgb = _rgb(image)
    for selection, line in jobs:
        rgb = text_fix.replace(rgb, selection, line, font_path, picked)
    result = Image.fromarray(rgb)
    note = "Done: %d replaced." % len(jobs)
    if blend:
        try:
            for selection, _line in jobs:
                result = _blend(result, selection, prompt, negative, strength, steps, cfg, sampler, resolution,
                                padding)
            note = "Done: %d replaced and blended in by the model." % len(jobs)
        except Exception as error:  # the drawn text is still worth showing
            note = "Text drawn, but blending failed: %s" % error
    result.info = dict(getattr(image, "info", None) or {})
    return result, note


def on_save(result):
    if result is None:
        return "Nothing to save yet."
    opts = shared.opts
    folder = getattr(opts, "outdir_samples", "") or getattr(opts, "outdir_img2img_samples", "")         or os.path.join("outputs", "img2img-images")
    saved = images.save_image(result, folder, "", info=(getattr(result, "info", None) or {}).get("parameters"),
                              extension=getattr(opts, "samples_format", "png"), suffix="-textfix")
    path = saved[0] if isinstance(saved, (tuple, list)) else saved
    return "Saved: %s" % os.path.abspath(path or folder)


def on_ui_tabs():
    fonts = list(text_fix.list_fonts().keys()) or ["default"]
    samplers = [sampler.name for sampler in sd_samplers.samplers_for_img2img] or ["Euler a"]
    with gr.Blocks(analytics_enabled=False) as tab:
        chosen = gr.State([])   # the lines picked for replacing, in the order of their numbers
        offered = gr.State([])  # the lines the search over the whole image came up with
        with gr.Row():
            with gr.Column(scale=2, min_width=260):
                source = gr.Image(label="Image", type="pil", interactive=True, height=320, elem_id="text_fix_source")
                text = gr.Textbox(label="New text", lines=2, elem_id="text_fix_text",
                                  placeholder="Several lines selected: one line of text for each, in order")
                with gr.Row():
                    font = gr.Dropdown(label="Font", choices=fonts, value=fonts[0], elem_id="text_fix_font")
                    color = gr.ColorPicker(label="Color", value="#ffffff", elem_id="text_fix_color")
                own_color = gr.Checkbox(label="Keep the color of the old letters", value=True,
                                        elem_id="text_fix_own_color")
                mode = gr.Radio(label="A click on the image", choices=[NEW, ADD, EXTEND], value=NEW,
                                elem_id="text_fix_mode")
                with gr.Row():
                    reach = gr.Slider(label="Search area", minimum=0.1, maximum=1.0, step=0.05, value=0.3,
                                      elem_id="text_fix_reach")
                    find = gr.Button("Find text", elem_id="text_fix_find")
                replace = gr.Button("Replace", variant="primary", elem_id="text_fix_replace")
                note = gr.Markdown("", elem_id="text_fix_note")
                with gr.Accordion("Blend in with the model", open=False):
                    blend = gr.Checkbox(label="Blend the new text in (inpainting pass)", value=True,
                                        elem_id="text_fix_blend")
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
            with gr.Column(scale=3):
                view = gr.Image(label="Click the text", type="pil", interactive=False, height=720,
                                elem_id="text_fix_view")
            with gr.Column(scale=3):
                result = gr.Image(label="Result", type="pil", interactive=False, height=720,
                                  elem_id="text_fix_result")
                with gr.Row():
                    again = gr.Button("Use as the image", elem_id="text_fix_again")
                    save = gr.Button("Save", elem_id="text_fix_save")

        # Where the "send to Text Fix" buttons under the galleries put their image.
        copypaste.add_paste_fields(TAB, source, None)
        source.change(on_source, inputs=[source, prompt, negative],
                      outputs=[view, chosen, offered, note, prompt, negative], show_progress=False)
        find.click(on_find, inputs=[source], outputs=[view, chosen, offered, note], show_progress=False)
        view.select(on_pick, inputs=[source, chosen, offered, mode, reach],
                    outputs=[view, chosen, offered, color, note], show_progress=False)
        replace.click(on_replace,
                      inputs=[source, chosen, text, font, color, own_color, blend, prompt, negative, strength,
                              steps, cfg, sampler, resolution, padding],
                      outputs=[result, note])
        again.click(lambda image: image, inputs=[result], outputs=[source], show_progress=False)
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
