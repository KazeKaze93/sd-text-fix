# Development

## Layout

```
text_fix/            the core: core.py (find, erase, write), fonts.py
scripts/             AUTOMATIC1111 / Forge / reForge: the tab and the model pass
javascript/          host page script: the icon under Generate
style.css            styles of the icon and the tab
comfy_nodes.py       ComfyUI node
__init__.py          ComfyUI entry point
fonts/bundled/       the bundled fonts and their licenses
docs/                this documentation and its pictures
```

## Constraints

- Python stays 3.9-compatible: `List` / `Optional` from `typing`, no lowercase generics.
- Host page script is ES5 style: no arrow functions, no template literals.
- No new Python dependencies. `numpy`, `opencv-python` and `Pillow` are what both hosts ship.
- The core takes and returns RGB `uint8` arrays and imports nothing from a host.
- New inputs of the ComfyUI node go at the end of `optional`: a saved workflow keeps its widget values by position.

## Running a change

**AUTOMATIC1111 / Forge / reForge.** `Reload UI` in the page footer is enough: the script drops the imported `text_fix` package on reload, so changes in the core are picked up without restarting the process. Refresh the browser page afterwards.

**ComfyUI.** Restart it.

**The core alone.** It runs in any Python that has the three packages:

```python
import numpy as np
from PIL import Image
import text_fix

rgb = np.asarray(Image.open("image.png").convert("RGB"))
for selection in text_fix.find_all(rgb):
    print(selection.quad, selection.color)
selection = text_fix.locate(rgb, 550, 724)            # the text at a point
out = text_fix.replace(rgb, selection, "POLICE", text_fix.Look())
Image.fromarray(out).save("out.png")
Image.fromarray(text_fix.preview(rgb, [selection])).save("found.png")
```

## Checking a change

There is no test suite yet. Before a change to the core is taken, it is run on a few images of different kinds and the results are looked at: thin text and bold text, light on dark and dark on light, text on a plate of its own, bent text, several lines. For each: what a click finds, what the search finds, and what is left after erasing.

Changes to the tab are checked in the running host after a hard refresh of the page.

## Git

Work goes on a feature branch (`feat/...`, `fix/...`), not on `main`.
