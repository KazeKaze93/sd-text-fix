# Text Fix

**Replace the gibberish text an image model draws on clothes, signs and equipment.**

One repository, two hosts: an **extension for AUTOMATIC1111 / Forge / reForge** and a **custom node for ComfyUI**.

## Install

**AUTOMATIC1111 / Forge / reForge.** Clone the repository into `extensions/` and restart the web UI.

**ComfyUI.** Clone it into `ComfyUI/custom_nodes/` and restart ComfyUI. The node is `Text Fix`, in the category `image/postprocessing`.

Nothing else is installed. It uses `numpy`, `opencv-python` and `Pillow`, which both hosts already ship.

## How to use (AUTOMATIC1111 / Forge / reForge)

1. Get the image into the `Text Fix` tab. Three ways:
   - the icon with the letter A in the row of tools under `Generate`;
   - the 🔤 button under the gallery of txt2img or img2img;
   - drop a file into `Image`.
2. The text found on the image is outlined in yellow. Click the one to replace: it turns green and gets a number. A click anywhere else looks for text at that spot.
3. Type the new text, pick a font, press `Replace`.

The old letters are erased, the new ones are drawn in the same place, at the same size, slant, bend and color. With `Blend the new text in` on, the model then runs a light inpainting pass over that spot, so the letters pick up the light and the texture of the surface.

`Use as the image` sends the result back to the start. `Save` writes it to the host's output folder for images (the img2img one, unless a common folder is set).

### Several lines at once

Set `A click on the image` to `Add a line` and click each text in turn. They are numbered in the order of the clicks. Type one line of new text for each number; a line left empty leaves that text as it is.

## Settings

| | |
|---|---|
| A click on the image | `New selection` starts over. `Add a line` selects one more text. `Extend the last line` joins a missed letter or a second word to the last selection. |
| Find text | Looks for text over the whole image again. It also runs by itself when an image arrives. |
| Search area | How far from the click the letters are looked for, as a share of the image's shorter side. It grows by itself when the line runs out of it. |
| Keep the color of the old letters | On: every text keeps its own color. Off: the color in the picker is used. |
| Denoising strength | How much the model may repaint. 0.25 to 0.35 keeps the letters readable. Higher values bring the gibberish back. |
| Prompt | Filled from the image when it carries its generation parameters. An empty prompt works too. |
| Working resolution | The size the spot is enlarged to for the inpainting pass. 1024 for SDXL models, 512 to 768 for SD 1.5. |
| Context around the text | How much of the surroundings the model sees. |

## ComfyUI

Place `Text Fix` after `VAE Decode`.

| Input | |
|---|---|
| `text` | One line for each text found, in the order of the numbers on the `found` output. An empty line leaves that text as it is. |
| `font`, `color` | `color` is `auto` (the color of the old letters) or `#rrggbb`. |
| `point_x`, `point_y` | Both at 0: the text is looked for over the whole image. Otherwise the place of the one text to replace, as a share of the width and the height. |

| Output | |
|---|---|
| `image` | The image with the text replaced. |
| `mask` | The places that were written on. Feed `image` and `mask` to an inpainting pass with a denoise of 0.25 to 0.35 to have the model blend the letters in. |
| `found` | The image with everything that was found outlined and numbered. Run once with an empty `text` to see the numbers. |

## Fonts

A few plain, heavy system fonts are listed. Put your own `.ttf` / `.otf` files into `fonts/` and reload: they come first in the list.

## Limits

- The search over the whole image goes by looks alone: at least three marks of one height and one color in a row, clearly unlike what surrounds them. Short, faint or handwritten text is missed, and a row of rivets or a patch of floor tiles is now and then taken for text. A click finds what the search missed.
- Bent text is followed as far as a smooth curve goes: a mug, a sleeve, a banner. Text across sharp folds will not follow them.
- Text tilted by more than about 25 degrees is found letter by letter. Use `Extend the last line`.
- Very small text, a few pixels high, is found poorly.

## License

GNU Affero General Public License v3.0. See `LICENSE`.
