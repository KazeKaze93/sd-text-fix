# Architecture

## Layers

| Layer | Location | Notes |
|---|---|---|
| Core | `text_fix/core.py`, `text_fix/fonts.py` | Finds, erases and writes text. numpy, OpenCV, Pillow. Knows nothing about the host. |
| A1111 / Forge / reForge | `scripts/text_fix_script.py` | The `Text Fix` tab, the model pass, the button under the galleries. |
| Host page script | `javascript/text_fix.js`, `style.css` | The icon under `Generate`, the switch to the tab. ES5 style. |
| ComfyUI | `__init__.py`, `comfy_nodes.py` | The `Text Fix` node. A1111-family hosts never import these. |

Everything the two hosts share is in the core. A host layer turns its own image type into an RGB `uint8` array, calls the core and turns the answer back.

## The core, step by step

### 1. Marks (`_passes`)

Letters are thin marks that stand out from what is around them. The image is searched four ways: light on dark and dark on light (morphological top-hat and black-hat), at two stroke widths. A mark counts when it is strong next to the strongest thing near it, so faint text beside a bright window is still seen.

### 2. A line of text (`_line_of`)

Starting from one mark, its neighbors are added while they are of its height and its color and stand side by side. The result is one line.

### 3. Letters or gaps (`_contrast`)

Between light letters the dark gaps are marks too, and just as regular. What tells them apart is the surroundings: the gaps have the color of what lies right around the line, the letters do not. The comparison uses a narrow band around the line, because text often sits on a plate or a patch of its own.

### 4. From a click (`locate`)

The mark nearest to the click is the seed. All four passes give an answer; the one that stands out most wins. The searched window grows when the line runs out of it. `add_to` joins the answer to an earlier selection.

### 5. Without a click (`find_all`)

Every mark is tried as a seed. A line is kept when it looks like text by itself: at least three marks, equal heights, equal stroke thickness, not solid blocks and not thin outline fragments, clearly unlike its surroundings. Lines found by more than one pass are kept once.

### 6. The selection (`Selection`)

A selection holds the pixels of the letters, their color, the direction of the line, and its upper and lower edge as polynomials of the place along the line: constants for straight text, lines for text that grows, parabolas for text on a bent surface.

### 7. Erasing (`erase`, `_fill`)

The letters, their soft edges and their shaded parts make a hole. It is filled from the pixels around it, each counted by how much it looks like the surface the text was on, near pixels first. A dark seam next to the text adds nothing to the fill.

### 8. Writing (`write`, `_text_tile`, `_glyphs`)

The text is drawn flat, four times larger than needed, capitals as tall as the old letters. Its strokes are thickened or thinned to match the old ones; it is spread towards the old width or squeezed into it. Then every pixel near the text looks up its value in that flat tile through the selection's edges, which bends the text into place. The ink is the old color plus the light of the surface under it.

### 9. The model pass

Not part of the core. The A1111-family script runs img2img inpainting over `blend_mask(selection)` at a low strength. The ComfyUI node returns the mask and leaves the pass to the workflow.

## Data that crosses the layers

- `Selection` objects live in the host's session state between clicks. Hosts may hand back copies, so two selections are compared by where they lie (`same`), never by identity.
- `Look` carries every setting of how the text is drawn.

## What is planned

The Gradio tab is to be replaced by a React editor served by the extension; see [ROADMAP.md](../ROADMAP.md). The core does not change with it.
