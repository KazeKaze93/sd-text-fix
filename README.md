# Text Fix

**Replace the gibberish text an image model draws on clothes, signs and equipment, without opening an image editor.**

Image models write `POLLICE` on a police vest and `LTAANING` over a bakery. Text Fix finds that text, wipes it and writes yours in its place: same spot, size, slant, bend and color, lit the way the surface under it is lit. The model then blends the letters in with a light inpainting pass.

One repository, two hosts: an **extension for AUTOMATIC1111 / Forge / reForge** and a **custom node for ComfyUI**.

![Three images as generated, and the same images with the text fixed](docs/images/hero.jpg)

> **Status: MVP, in active development.** It works and is useful today, but the search still misses some text and finds some that is not there, and the editor is a plain Gradio tab. What comes next is in the [roadmap](ROADMAP.md).

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Install](#install)
- [Quick start](#quick-start)
- [The editor](#the-editor)
- [Several lines at once](#several-lines-at-once)
- [Settings](#settings)
- [The model pass](#the-model-pass)
- [ComfyUI](#comfyui)
- [Fonts](#fonts)
- [Limits](#limits)
- [Roadmap](#roadmap)
- [For developers](#for-developers)
- [License](#license)

## What it does

| | |
|---|---|
| **Finds the text** | Every line that looks like text is outlined when an image arrives. A click finds what the search missed. |
| **Erases it** | The old letters are painted over with the surface they were written on. |
| **Writes yours** | Same place, size, slant and bend. Strokes as thick as the old ones, the old color, the light and shadow of the surface. |
| **Live preview** | The result follows every setting as you change it, with no model involved. |
| **Blends it in** | One light inpainting pass over that spot, so the letters take on the texture of the surface. |
| **Several lines** | Pick any number of texts and give each its own line. |
| **30 fonts** | 16 bundled, a few system ones, and any you drop into `fonts/`. |

![The storefront, before and after](docs/images/shop.jpg)

## Requirements

| | |
|---|---|
| Host | AUTOMATIC1111, Forge or reForge; or ComfyUI |
| Python packages | `numpy`, `opencv-python`, `Pillow` 9.2 or newer. Both hosts already ship them: nothing is installed. |
| Node.js | Not needed. |
| Models | None of its own. The model pass uses the checkpoint you have loaded. |

## Install

**AUTOMATIC1111 / Forge / reForge.** Open `Extensions` → `Install from URL`, paste the address below and press `Install`. Then restart the web UI.

```
https://github.com/KazeKaze93/sd-text-fix
```

Or from a terminal:

```
cd extensions
git clone https://github.com/KazeKaze93/sd-text-fix.git
```

**ComfyUI.**

```
cd ComfyUI/custom_nodes
git clone https://github.com/KazeKaze93/sd-text-fix.git
```

Restart ComfyUI. The node is `Text Fix`, in the category `image/postprocessing`.

**Update** either one with `git pull` in the `sd-text-fix` folder, then restart the host and refresh the browser page.

## Quick start

1. Generate an image. Press the icon with the letter **A** in the row of tools under `Generate`.

   ![The Text Fix icon under Generate](docs/images/tools.jpg)

2. The `Text Fix` tab opens with the image. The text found on it is outlined in yellow. Click the one to replace.
3. Type the new text. `Result` shows it at once.
4. Press `Blend in with the model`, then `Save`.

The 🔤 button under the gallery of txt2img and img2img does the same as the icon. A file dropped into `Image` works too.

## The editor

![The Text Fix tab](docs/images/editor.jpg)

| | |
|---|---|
| **Left** | The image, the new text, the font and the color, and the look of the letters. |
| **Middle** | The image to click on. Yellow: what the search found. Green with a number: what is selected. The line above it says what to do next. |
| **Right** | The result. It is a preview until `Blend in with the model` is pressed. |

`Use as the image` sends the result back to the start, to go on with the next text. `Undo` takes that back. `Save` writes the result to the host's output folder for images (the img2img one, unless a common folder is set), with the generation parameters of the source image kept.

## Several lines at once

Set `A click on the image` to `Add a line` and click each text in turn. They are numbered in the order of the clicks. Type one line of new text for each number; a line left empty leaves that text as it is.

![Three lines selected and replaced](docs/images/lines.jpg)

When the search splits one line in two, or a click misses a letter, set it to `Extend the last line` and click the missing part: it joins the last selection.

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

## The model pass

`Blend in with the model` runs img2img inpainting over the text alone, at a low denoising strength, with the checkpoint that is loaded. The letters keep their shape; the model adds what paint on that surface would have.

![The awning as drawn, and after the model pass](docs/images/model-pass.jpg)

| | |
|---|---|
| Denoising strength | How much the model may repaint. 0.25 to 0.35 keeps the letters readable. Higher values bring the gibberish back, one letter at a time. |
| Prompt | Filled from the image when it carries its generation parameters. An empty prompt works too. Words that ask for text ("text on clothes") make the model add letters of its own nearby: take them out. |
| Working resolution | The size the spot is enlarged to for the pass. 1024 for SDXL models, 512 to 768 for SD 1.5. |
| Context around the text | How much of the surroundings the model sees. |

The pass has a random seed. When it changes a letter, press the button again or lower the strength.

## ComfyUI

Place `Text Fix` after `VAE Decode`.

| Input | |
|---|---|
| `text` | One line for each text found, in the order of the numbers on the `found` output. An empty line leaves that text as it is. |
| `font`, `color` | `color` is `auto` (the color of the old letters) or `#rrggbb`. |
| `point_x`, `point_y` | Both at 0: the text is looked for over the whole image. Otherwise the place of the one text to replace, as a share of the width and the height. |
| `size`, `spread`, `match_stroke`, `unevenness`, `shading`, `opacity`, `soften`, `seed` | The look of the letters, as in the settings above. |

| Output | |
|---|---|
| `image` | The image with the text replaced. |
| `mask` | The places that were written on. Feed `image` and `mask` to an inpainting pass with a denoise of 0.25 to 0.35 to have the model blend the letters in. |
| `found` | The image with everything that was found outlined and numbered. Run once with an empty `text` to see the numbers. |

The node has no editor yet: the text is picked by its number or by a point.

## Fonts

Sixteen fonts are bundled in `fonts/bundled/` (their licenses are in `fonts/bundled/licenses/`), and a few plain, heavy system fonts are listed after them. Put your own `.ttf` / `.otf` files into `fonts/` and reload: they come first in the list.

## Limits

- **The search goes by looks alone.** A line has to show at least three marks of one height, color and stroke in a row, clearly unlike what surrounds them. Short, faint or handwritten text is missed, and now and then a lock of hair or the edge of a collar is taken for text. A click finds what the search missed; what it found by mistake is simply not clicked.
- **Large decorative lettering** is often found in parts. Use `Extend the last line`.
- **Bent text** is followed as far as a smooth curve goes: a mug, a sleeve, a banner. Text across sharp folds will not follow them.
- **Text tilted by more than about 25 degrees** is found letter by letter.
- **Very small text**, a few pixels high, is found poorly.
- **Speech bubbles** are found line by line. Lettering a whole bubble is what [Comic Lettering](https://github.com/KazeKaze93/sd-comic-lettering) is for.

## Roadmap

The plan, with everything that has been proposed so far, is in [ROADMAP.md](ROADMAP.md). The largest item is a visual editor of its own, in place of the Gradio tab.

## For developers

| | |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | The layers, and how text is found, erased and written. |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Working on the code: layout, reloading, checking a change. |

## License

GNU Affero General Public License v3.0. See [LICENSE](LICENSE). The bundled fonts keep their own licenses, in `fonts/bundled/licenses/`.
