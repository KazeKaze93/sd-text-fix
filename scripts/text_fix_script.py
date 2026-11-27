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


def on_source(image, prompt, negative):
    if image is None:
        return None, None, "", prompt, negative
    found_prompt, found_negative = _prompts_of(image)
    return image, None, HINT, found_prompt or prompt, found_negative or negative


def on_pick(image, selection, mode, reach, event: gr.SelectData):
    if image is None:
        return None, None, gr.update(), ""
    rgb = _rgb(image)
    x, y = int(event.index[0]), int(event.index[1])
    earlier = selection if mode == "Add to the selection" else None
    found = text_fix.locate(rgb, x, y, reach=reach, add_to=earlier)
    if found is None:
        return image, None, gr.update(), "No text found there. Click right on a letter, or raise the search area."
    note = "Selected: %d x %d px. Type the new text and press Replace." % (round(found.width()), round(found.height()))
    return Image.fromarray(text_fix.outline(rgb, found)), found, _hex(found.color), note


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


def on_replace(image, selection, text, font, color, blend, prompt, negative, strength, steps, cfg, sampler,
               resolution, padding):
    if image is None:
        return None, "Drop an image in first."
    if selection is None:
        return None, HINT
    if not (text or "").strip():
        return None, "Type the new text."
    rgb = _rgb(image)
    out = text_fix.replace(rgb, selection, text, text_fix.list_fonts().get(font), text_fix.parse_color(color))
    result = Image.fromarray(out)
    note = "Done."
    if blend:
        try:
            result = _blend(result, selection, prompt, negative, strength, steps, cfg, sampler, resolution, padding)
            note = "Done, blended in by the model."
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
        selection = gr.State(None)
        with gr.Row():
            with gr.Column(scale=2, min_width=260):
                source = gr.Image(label="Image", type="pil", interactive=True, height=320, elem_id="text_fix_source")
                text = gr.Textbox(label="New text", lines=1, elem_id="text_fix_text")
                with gr.Row():
                    font = gr.Dropdown(label="Font", choices=fonts, value=fonts[0], elem_id="text_fix_font")
                    color = gr.ColorPicker(label="Color", value="#ffffff", elem_id="text_fix_color")
                mode = gr.Radio(label="A click on the image", choices=["New selection", "Add to the selection"],
                                value="New selection", elem_id="text_fix_mode")
                reach = gr.Slider(label="Search area", minimum=0.1, maximum=1.0, step=0.05, value=0.3,
                                  elem_id="text_fix_reach")
                replace = gr.Button("Replace", variant="primary", elem_id="text_fix_replace")
                note = gr.Markdown("", elem_id="text_fix_note")
                with gr.Accordion("Blend in with the model", open=False):
                    blend = gr.Checkbox(label="Blend the new text in (inpainting pass)", value=True,
                                        elem_id="text_fix_blend")
                    strength = gr.Slider(label="Denoising strength", minimum=0.05, maximum=0.6, step=0.01, value=0.3,
                                         elem_id="text_fix_strength")
                    prompt = gr.Textbox(label="Prompt", lines=2, elem_id="text_fix_prompt")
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

        source.change(on_source, inputs=[source, prompt, negative],
                      outputs=[view, selection, note, prompt, negative], show_progress=False)
        view.select(on_pick, inputs=[source, selection, mode, reach], outputs=[view, selection, color, note],
                    show_progress=False)
        replace.click(on_replace,
                      inputs=[source, selection, text, font, color, blend, prompt, negative, strength, steps, cfg,
                              sampler, resolution, padding],
                      outputs=[result, note])
        again.click(lambda image: image, inputs=[result], outputs=[source], show_progress=False)
        save.click(on_save, inputs=[result], outputs=[note], show_progress=False)
    return [(tab, "Text Fix", "text_fix")]


script_callbacks.on_ui_tabs(on_ui_tabs)
