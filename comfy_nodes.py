"""ComfyUI node: place it after VAE Decode.

The node erases the gibberish text and draws the new one. Its second output is a mask of
the places it wrote on: feed the image and that mask to an inpainting pass with a low
denoise (0.25 to 0.35) to have the model blend the letters in.
"""
import numpy as np
import torch

from .text_fix import blend_mask, find_all, list_fonts, locate, parse_color, preview, replace

AUTO = "auto"


class TextFix(object):
    @classmethod
    def INPUT_TYPES(cls):
        fonts = list(list_fonts().keys()) or ["default"]
        return {"required": {
            "image": ("IMAGE",),
            "text": ("STRING", {"multiline": True, "default": "", "tooltip": (
                "One line for each piece of text found, in the order of the numbers on the `found` output. "
                "An empty line leaves that text as it is.")}),
            "font": (fonts,),
            "color": ("STRING", {"default": AUTO, "tooltip": "auto: the color of the old letters. Or #rrggbb."}),
            "point_x": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.001, "tooltip": (
                "Both points at 0: the text is looked for over the whole image. Otherwise: the place of the "
                "text to replace, as a share of the image's width and height.")}),
            "point_y": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.001}),
            "search_area": ("FLOAT", {"default": 0.3, "min": 0.1, "max": 1.0, "step": 0.05}),
        }}

    RETURN_TYPES = ("IMAGE", "MASK", "IMAGE")
    RETURN_NAMES = ("image", "mask", "found")
    FUNCTION = "run"
    CATEGORY = "image/postprocessing"

    def run(self, image, text, font, color, point_x, point_y, search_area):
        font_path = list_fonts().get(font)
        picked = None if color.strip().lower() in ("", AUTO) else parse_color(color)
        lines = text.split("\n")
        frames, masks, views = [], [], []
        for frame in image:
            rgb = (frame[..., :3].cpu().numpy() * 255.0).clip(0, 255).astype(np.uint8)
            height, width = rgb.shape[:2]
            if point_x > 0 or point_y > 0:
                one = locate(rgb, int(point_x * (width - 1)), int(point_y * (height - 1)), reach=search_area)
                found = [one] if one is not None else []
                jobs = [(found[0], " ".join(text.split()))] if found else []
            else:
                found = find_all(rgb)
                jobs = list(zip(found, lines))
            if not found:
                print("[Text Fix] no text found in the image")
            view = preview(rgb, found)
            mask = np.zeros((height, width), bool)
            for selection, line in jobs:
                if line.strip():
                    rgb = replace(rgb, selection, line, font_path, picked)
                    mask |= blend_mask(rgb.shape, selection)
            frames.append(torch.from_numpy(rgb.astype(np.float32) / 255.0))
            masks.append(torch.from_numpy(mask.astype(np.float32)))
            views.append(torch.from_numpy(view.astype(np.float32) / 255.0))
        return (torch.stack(frames), torch.stack(masks), torch.stack(views))


NODE_CLASS_MAPPINGS = {"TextFix": TextFix}
NODE_DISPLAY_NAME_MAPPINGS = {"TextFix": "Text Fix"}
