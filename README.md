# Text Fix

**Replace the gibberish text an image model draws on clothes, signs and equipment, without opening an image editor.**

Image models write `POLLICE` on a police vest and `LTAANING` over a bakery. Text Fix finds that text, wipes it and writes yours in its place: same spot, size, slant, bend and color, lit the way the surface under it is lit. The model then blends the letters in with a light inpainting pass.

One repository, two hosts: an **extension for AUTOMATIC1111 / Forge / reForge** and a **custom node for ComfyUI**.

![Three images as generated, and the same images with the text fixed](docs/images/hero.jpg)

> **Status: MVP, in active development.** It works and is useful today, but the search still misses some text and finds some that is not there. What comes next is in the [roadmap](ROADMAP.md).

## Contents

- [What it does](#what-it-does)
- [Requirements](#requirements)
- [Install](#install)
- [Quick start](#quick-start)
- [The editor](#the-editor)
- [Several lines at once](#several-lines-at-once)
- [Shaping the selection](#shaping-the-selection)
- [A block of lines](#a-block-of-lines)
- [Erasing](#erasing)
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
| **A visual editor** | Opens over the WebUI page or from the ComfyUI node. The new text shows at once and follows every setting, with no model involved. |
| **Blends it in** | One light inpainting pass over that spot, so the letters take on the texture of the surface. |
| **Several lines** | Pick any number of texts and give each its own line. |
| **30 fonts** | 16 bundled, a few system ones, and any you drop into `fonts/`. |

![The storefront, before and after](docs/images/shop.jpg)

## Requirements

| | |
|---|---|
| Host | AUTOMATIC1111, Forge or reForge; or ComfyUI |
| Python packages | `numpy`, `opencv-python`, `Pillow` 9.2 or newer. Both hosts already ship them: nothing is installed. |
| Node.js | Not needed. The editor comes built. |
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

2. The editor opens over the page with the image. The text found on it is outlined in yellow. Click the one to replace.
3. Type the new text. The image shows it at once.
4. Press `Blend in with the model`, then `To gallery` or `Save`.

The 🔤 button under the gallery of txt2img and img2img opens the editor the same way. In the editor, a file can also be dropped in, pasted, or opened with the folder icon.

## The editor

![The editor](docs/images/editor.jpg)

| | |
|---|---|
| **Top bar** | How a click picks text, the search, and what is done with the result. |
| **Image** | Yellow: what the search found. Green with a number: what is selected. `Original` and `Result` switch between the image and the new text (the `O` key does the same). The mouse wheel zooms, a drag moves the image. |
| **Side panel** | A text field for every selected line, the look of the letters, and the model pass. |
| **Status line** | What to do next, and what went wrong when something did. |

`Use as the image` makes the result the image to go on with the next text. `Undo` takes that back. `Save` writes the result to the host's output folder for images (the img2img one, unless a common folder is set), with the generation parameters of the source image kept. `To gallery` puts the result into the gallery of the tab the image came from and closes the editor. `Esc` closes it too.

The settings of the look and of the model pass are kept between sessions.

## Several lines at once

Switch the click to `Add a line` and click each text in turn. They are numbered in the order of the clicks, and each gets its own text field. A line left empty leaves that text as it is.

![Three lines selected and replaced](docs/images/lines.jpg)

When the search splits one line in two, or a click misses a letter, switch to `Extend` and click the missing part: it joins the active line.

## Shaping the selection

The selected line you work on (the active one, with a frame in the side panel) has handles:

| | |
|---|---|
| **The four corners** | Where the new text goes. Pull one corner to make the text taller at that end, or to fit it to a sign seen at an angle. |
| **The round handle above the line** | The bend: drag it up or down and the line arcs over a mug, a banner, a sleeve. |
| **The handle in the middle** | Moves the whole place for the text. |

The handles change only where the new text is written: the old letters are erased where they were. `Shape` in the line's row puts the place back where the letters gave it. A click on a selected line makes it the active one.

## A block of lines

The lines of a speech bubble or a sign belong together. Select them with `Add a line`, then press `Join` in the `Text` header: they become one block, with one text field. A line break in it starts a new line of the new text; the lines share the block's height and each is centered. `Split` takes the block apart again.

![Three lines joined into one block, with the handles of the selection](docs/images/block.jpg)

## Erasing

`Erase only` in a line's row erases the old letters and writes nothing in their place.

What the search left behind (a stray letter, an underline, a mark next to the text) is painted over with the `Brush`: pick the line, switch to `Brush`, set its size and paint. The strokes are erased together with that line's letters. `Strokes` in the line's row removes them; `Esc` leaves the brush.

## Settings

**Top bar**

| | |
|---|---|
| Select, Add a line, Extend, Brush | What a click on the image does: select one line and only it; add one more line; join a missed letter or a second word to the active line; paint over what has to be erased with the active line. |
| Find text | Looks for text over the whole image again. It also runs by itself when an image arrives. |
| The eye | Hides the yellow outlines when they are in the way. |
| Reach | How far from a click the letters are looked for. It grows by itself when the line runs out of it. |

**Text**

| | |
|---|---|
| The fields | One for each selected line, in the font chosen below. A line break starts a new line of text. The swatch shows the color the letters will have. |
| Erase only, Shape, Strokes, Split | Under each field: erase without writing; undo the hand-set shape; remove the brush strokes; take a block apart. |
| Join, Clear | In the header: take all the selected lines as one block; unselect everything. |

**Letters**

| | |
|---|---|
| Font | The fonts in `fonts/`, the 16 bundled ones, then a few system fonts. Each is shown in its own face. |
| Color, Old letters' color | On: every line keeps the color its old letters had. Picking a color turns it off. |
| Size | 1.00 gives letters as tall as the old ones. |
| Spread to the old width | A text shorter than the old one is spread towards the old width: first by spacing the letters, then by widening them a little. |
| Strokes as thick as the old letters' | Thickens or thins the font's strokes to match the old text. Off: `Thinner / bolder` sets it by hand. |
| Hand-made unevenness | Tilts, shifts and resizes each letter a little, as hand lettering is. The button beside it rolls the dice again. |

**On the surface**

| | |
|---|---|
| Light and shadow of the surface | Where the surface under a letter is brighter or darker, so is the letter: highlights and folds run over the text. |
| Opacity, Soft edges | How solid the paint is, and how sharp its edges are. |
| Move right, Move down | A nudge, in letter heights. `Place` puts the text back. |

## The model pass

`Blend in with the model` (or `Ctrl + Enter`) runs img2img inpainting over the text alone, at a low denoising strength, with the checkpoint that is loaded. The letters keep their shape; the model adds what paint on that surface would have.

![The awning as drawn, and after the model pass](docs/images/model-pass.jpg)

| | |
|---|---|
| Denoising strength | How much the model may repaint. 0.25 to 0.35 keeps the letters readable. Higher values bring the gibberish back, one letter at a time. |
| Prompt | Filled from the image when it carries its generation parameters. An empty prompt works too. Words that ask for text ("text on clothes") make the model add letters of its own nearby: take them out. |
| Sampler, Steps, CFG | As in img2img. |
| Resolution | The size the spot is enlarged to for the pass. 1024 for SDXL models, 512 to 768 for SD 1.5. |
| Context | How much of the surroundings the model sees. |

The pass has a random seed. When it changes a letter, press the button again or lower the strength.

## ComfyUI

Place `Text Fix` after `VAE Decode` and run the workflow once. Then press `Open editor` on the node: the same editor opens with the image the node received. What you select and type there, and the look, are kept in the node, and the next run of the workflow gives the picture the editor showed.

The model pass belongs to the workflow in ComfyUI: feed the node's `image` and `mask` outputs to an inpainting pass with a denoise of 0.25 to 0.35.

Without the editor, the node picks the text itself:

| Input | |
|---|---|
| `text` | One line for each text found, in the order of the numbers on the `found` output. An empty line leaves that text as it is. Not used once lines are picked in the editor. |
| `font`, `color` | `color` is `auto` (the color of the old letters) or `#rrggbb`. |
| `point_x`, `point_y` | Both at 0: the text is looked for over the whole image. Otherwise the place of the one text to replace, as a share of the width and the height. |
| `size`, `spread`, `match_stroke`, `unevenness`, `shading`, `opacity`, `soften`, `seed`, `weight`, `shift_x`, `shift_y` | The look of the letters, as in the settings above. The editor writes them too. |

| Output | |
|---|---|
| `image` | The image with the text replaced. |
| `mask` | The places that were written on, for the inpainting pass. |
| `found` | The image with everything that was found outlined, and what is replaced numbered. |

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

The plan, with everything that has been proposed so far, is in [ROADMAP.md](ROADMAP.md): handles and an eraser for the selection, outlines, shadows and materials for the letters, several variants of the model pass, presets and batch work.

## For developers

| | |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | The layers, and how text is found, erased and written. |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Working on the code: layout, reloading, checking a change. |

## License

GNU Affero General Public License v3.0. See [LICENSE](LICENSE). The bundled fonts keep their own licenses, in `fonts/bundled/licenses/`.
