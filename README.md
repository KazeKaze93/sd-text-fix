# Text Fix

**Replace the gibberish text an image model draws on clothes, signs and equipment.**

An extension for AUTOMATIC1111 / Forge / reForge. It adds a `Text Fix` tab.

## How to use

1. Drop an image into `Image`. A PNG that still carries its generation parameters fills the prompt fields by itself.
2. Click the text in the middle image. A green box shows what was found.
3. Type the new text, pick a font, press `Replace`.

The old letters are erased, the new ones are drawn in the same place, at the same size, slant and color. With `Blend the new text in` on, the model then runs a light inpainting pass over that spot, so the letters pick up the light and the texture of the surface.

`Use as the image` sends the result back to the start, to fix the next piece of text. `Save` writes it to the host's output folder for images (the img2img one, unless a common folder is set).

## Settings

| | |
|---|---|
| A click on the image | `New selection` starts over; `Add to the selection` joins a second word or a missed letter to the box. |
| Search area | How far from the click the letters are looked for, as a share of the image's shorter side. |
| Color | Taken from the old letters on every click; change it to override. |
| Denoising strength | How much the model may repaint. 0.25 to 0.35 keeps the letters readable. Higher values bring the gibberish back. |
| Working resolution | The size the spot is enlarged to for the inpainting pass. 1024 for SDXL models, 512 to 768 for SD 1.5. |
| Context around the text | How much of the surroundings the model sees. |

## Fonts

A few plain, heavy system fonts are listed. Put your own `.ttf` / `.otf` files into `fonts/` and reload the UI: they come first in the list.

## Requirements

Nothing to install. It uses `numpy`, `opencv-python` and `Pillow`, which the host already ships.

## Limits

- The text is found from a click, not by itself.
- The new text lies in a flat box. Text across strong folds or around a cylinder will not follow the surface.
- Very small text, a few pixels high, is found poorly. Click right on a letter.
- One line per click. For two lines, fix one, press `Use as the image`, fix the other.
