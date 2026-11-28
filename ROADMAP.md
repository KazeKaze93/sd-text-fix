# Roadmap

Text Fix is an MVP in active development. This is what is planned, in the order it is meant to be done. Nothing here has a date.

## Done

- Text found from a click, and by a search over the whole image.
- Erasing with the surface the text was written on.
- New text in the place of the old: size, slant, bend, color, stroke thickness, light and shadow of the surface.
- Live preview; several lines at once; `Use as the image` with `Undo`.
- A model pass that blends the letters in.
- Buttons under the galleries and an icon under `Generate`.
- ComfyUI node with `image`, `mask` and `found` outputs.
- 16 bundled fonts.

## Next: an editor of its own

The tab is built from Gradio parts today. It will be replaced by a visual editor written in React, TypeScript and Tailwind with shadcn/ui, shown over the host page and served by the extension itself, the same in AUTOMATIC1111 / Forge / reForge and in ComfyUI. The core that finds, erases and writes text stays as it is.

- [ ] The editor as a React page in an iframe, with no Gradio parts.
- [ ] The same editor on the ComfyUI node, behind an `Open editor` button.
- [ ] Settings kept between sessions.

## Picking the text

- [ ] Handles on the selection: drag its corners and its bend with the mouse when the search got it wrong.
- [ ] An eraser brush: paint over what has to go together with the text.
- [ ] An optional neural text detector, for handwritten and faint text.
- [ ] Reading the old text and putting it in the text field as a start.
- [ ] The lines of a speech bubble taken as one block, with line breaks.

## The look of the text

- [ ] Font matching: pick the font in the list that is closest to the old letters.
- [ ] Outline and shadow of the letters, as on patches and signs.
- [ ] Gradients and two colors, when the old text had them.
- [ ] Material effects: embroidery, a worn stencil, neon, engraving.
- [ ] Text along any curve, drawn with one stroke.
- [ ] Line breaks inside one selection.
- [ ] Erase only, with no new text.

## Working with the model

- [ ] Several variants of the model pass to choose from, in one run.
- [ ] Before and after under one slider.
- [ ] A model pass guided by the outline of the letters (ControlNet), so that the strength can go up without the letters changing.
- [ ] Words that ask for text taken out of the prompt by themselves.

## Workflow

- [ ] Automatic mode during generation: a text set in advance goes onto the most prominent text of every image.
- [ ] A whole folder at once.
- [ ] Presets for the look.
- [ ] `Send to img2img` and `Send to inpaint` under the result.
- [ ] A ComfyUI node for the model pass, so the chain need not be built by hand.
- [ ] A list of replacements: "when N texts are found, write these words".

## Known weak spots

These are bugs and rough edges rather than features, and are worked on alongside the above.

- The search takes hair, collars and tiles for text now and then.
- Large decorative lettering is found in parts.
- The model pass can change a letter at a higher strength.
- A1111, Forge and ComfyUI are not yet tested as thoroughly as reForge.
