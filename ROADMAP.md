# Roadmap

Text Fix is an MVP in active development. This is what is planned, in the order it is meant to be done. Nothing here has a date.

## Done

- Text found from a click, and by a search over the whole image.
- Erasing with the surface the text was written on.
- New text in the place of the old: size, slant, bend, color, stroke thickness, light and shadow of the surface.
- Live preview; several lines at once; `Use as the image` with `Undo`.
- A visual editor of its own, in place of the Gradio tab.
- A model pass that blends the letters in.
- Buttons under the galleries and an icon under `Generate`.
- ComfyUI node with `image`, `mask` and `found` outputs.
- 16 bundled fonts.

## An editor of its own

- [x] The editor as a React page in an iframe, with no Gradio parts: React, TypeScript, Tailwind, shadcn-style parts.
- [x] The same editor on the ComfyUI node, behind an `Open editor` button; the node keeps what is picked and typed.
- [x] Settings kept between sessions.
- [x] Zoom and pan; the original and the result in turn; a text field for each selected line; fonts shown in their own face.

## Picking the text

- [x] Handles on the selection: drag its corners and its bend with the mouse when the search got it wrong.
- [x] An eraser brush: paint over what has to go together with the text.
- [x] An optional neural text detector, for large, handwritten and faint text (PP-OCR in ONNX).
- [x] Reading the old text and putting it in the text field as a start.
- [ ] Reading other scripts than the Latin one (Cyrillic, Japanese and the rest: PP-OCR has readers for them).
- [ ] A click that uses the detector too, around the clicked point.
- [x] The lines of a speech bubble taken as one block, with line breaks.

## The look of the text

- [x] Font matching: the fonts in the list closest to the old letters, by the shapes of the letters.
- [x] Outline and shadow of the letters, as on patches and signs.
- [x] Gradients and two colors.
- [ ] Two colors taken from the old letters by themselves, when they had them.
- [x] Material effects: embroidery, a worn stencil, neon, engraving.
- [x] Text along any curve, drawn with one stroke.
- [x] Text laid over relief: a warp grid to fit by hand, and the folds guessed from the surface's light and shadow.
- [ ] Relief beyond a displacement map: letters foreshortened by the shape of a ball, a mug or a body, from a depth estimate.
- [x] Line breaks inside one selection.
- [x] Erase only, with no new text.

## Working with the model

- [x] Several variants of the model pass to choose from, in one run.
- [x] Before and after under one slider.
- [x] A model pass guided by the edges of the letters (ControlNet), so that the strength can go up without the letters changing.
- [x] Words that ask for text taken out of the prompt by themselves.

## Workflow

- [x] Automatic mode during generation: a text set in advance goes onto the most prominent text of every image.
- [x] A whole folder at once.
- [x] Presets for the look.
- [x] `Send to img2img` and `Send to inpaint` under the result.
- [x] A ComfyUI node for the model pass, so the chain need not be built by hand.
- [x] A list of replacements: one line for each text found, the most prominent first; a dash erases.

## Known weak spots

These are bugs and rough edges rather than features, and are worked on alongside the above.

- The search by looks takes hair, eyes, collars and tiles for text now and then, and misses large heavy lettering; the detector rarely does either, but it is optional.
- Large decorative lettering is found in parts by the search by looks.
- A click away from any text could select a large patch that is not text; a click now has to land on something that looks like a line of text, but a lock of hair can still pass.
- The model pass can change a letter at a higher strength, most of all where the letter lies on a fold or a seam. Variants, the cleaned prompt and the ControlNet guide make it rarer, but a letter across a dark seam is still lost: the model draws the seam back over it.
- A1111, Forge and ComfyUI are not yet tested as thoroughly as reForge.
