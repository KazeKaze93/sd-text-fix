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
3. Type the new text. `Result` shows it at once, and follows every setting as you change it.
4. When it looks right, press `Blend in with the model`.

The old letters are erased and the new ones are drawn in the same place, at the same size, slant, bend and color, with strokes as thick as the old ones and lit the way the surface under them is lit. The model then runs a light inpainting pass over that spot, so the letters take on the texture of the surface.

The line above the middle image says what to do next.

`Use as the image` sends the result back to the start, `Undo` takes that back. `Save` writes the result to the host's output folder for images (the img2img one, unless a common folder is set).

### Several lines at once

Set `A click on the image` to `Add a line` and click each text in turn. They are numbered in the order of the clicks. Type one line of new text for each number; a line left empty leaves that text as it is.

## Settings

**The text**

| | |
|---|---|
| Font | The fonts in `fonts/`, the 16 bundled ones, then a few system fonts. |
| Color, Keep the color of the old letters | On: every text keeps its own color. Picking a color by hand turns it off. |

**Letters**

| | |
|---|---|
| Size | 1 gives letters as tall as the old ones. |
| Spread to the old width | A text shorter than the old one is spread towards the old width: first by spacing the letters, then by widening them a little. |
| Strokes as thick as the old letters' | Thickens or thins the font's strokes to match the old text. Off: the slider below sets it by hand. |
| Hand-made unevenness, Variant | Tilts, shifts and resizes each letter a little, as hand lettering is. `Variant` picks another roll of the dice. |

**On the surface**

| | |
|---|---|
| Light and shadow of the surface | Where the surface under a letter is brighter or darker, so is the letter: highlights and folds run over the text. |
| Opacity, Soft edges | How solid the paint is, and how sharp its edges are. |
| Move right, Move down | A nudge, in letter heights. |

**Under the middle image**

| | |
|---|---|
| A click on the image | `New selection` starts over. `Add a line` selects one more text. `Extend the last line` joins a missed letter or a second word to the last selection. |
| Find text | Looks for text over the whole image again. It also runs by itself when an image arrives. |
| Clear selection | Unselects everything. |
| Show what the search found | Hides the yellow outlines when they are in the way. |
| Search area of a click | How far from the click the letters are looked for, as a share of the image's shorter side. It grows by itself when the line runs out of it. |

**Model pass**

| | |
|---|---|
| Denoising strength | How much the model may repaint. 0.25 to 0.35 keeps the letters readable. Higher values bring the gibberish back. |
| Prompt | Filled from the image when it carries its generation parameters. An empty prompt works too. Words that ask for text ("text on clothes") make the model add letters of its own nearby: take them out. |
| Working resolution | The size the spot is enlarged to for the inpainting pass. 1024 for SDXL models, 512 to 768 for SD 1.5. |
| Context around the text | How much of the surroundings the model sees. |

## ComfyUI

Place `Text Fix` after `VAE Decode`.

| Input | |
|---|---|
| `text` | One line for each text found, in the order of the numbers on the `found` output. An empty line leaves that text as it is. |
| `font`, `color` | `color` is `auto` (the color of the old letters) or `#rrggbb`. |
| `size`, `spread`, `match_stroke`, `unevenness`, `shading`, `opacity`, `soften`, `seed` | The look of the letters, as in the settings above. |
| `point_x`, `point_y` | Both at 0: the text is looked for over the whole image. Otherwise the place of the one text to replace, as a share of the width and the height. |

| Output | |
|---|---|
| `image` | The image with the text replaced. |
| `mask` | The places that were written on. Feed `image` and `mask` to an inpainting pass with a denoise of 0.25 to 0.35 to have the model blend the letters in. |
| `found` | The image with everything that was found outlined and numbered. Run once with an empty `text` to see the numbers. |

## Fonts

Sixteen fonts are bundled in `fonts/bundled/` (their licenses are in `fonts/bundled/licenses/`), and a few plain, heavy system fonts are listed after them. Put your own `.ttf` / `.otf` files into `fonts/` and reload: they come first in the list.

## Limits

- The search over the whole image goes by looks alone: at least three marks of one height and one color in a row, clearly unlike what surrounds them. Short, faint or handwritten text is missed, and a row of rivets or a patch of floor tiles is now and then taken for text. A click finds what the search missed.
- Bent text is followed as far as a smooth curve goes: a mug, a sleeve, a banner. Text across sharp folds will not follow them.
- Text tilted by more than about 25 degrees is found letter by letter. Use `Extend the last line`.
- Very small text, a few pixels high, is found poorly.

## License

GNU Affero General Public License v3.0. See `LICENSE`.
