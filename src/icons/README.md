# Model and provider icons

Every model card shows a logo from this folder. To use one, type its name; the name is the file name without `.svg`.

1. Find the name: run `python3 tools/build.py` and open `dist/icons/index.html`, a searchable page of every icon. Click one to copy its name.
2. Put the name in the model's entry in `data/models.json`: `"icon": "qwen"`.
3. Build again. A name that isn't here stops the build and suggests the closest ones.

Size, position and color are automatic (`src/partials/fit-icon.js`). Never set them for one logo.

**No logo here?** Leave the name as `""` and the card shows a plain box. To add one, save the maker's own one-color SVG in `providers/`
and use its file name. The build rejects a file that has its own colors, gradients or outlines instead of filled shapes.

- `providers/`: company logos. They show on the cards, in the table and, drawn in 3D, on the red panel.
- `models/`: a symbol that belongs to one model, for a maker that has no logo. It shows wherever that model does.

The provider icons come from [Lobe Icons](https://github.com/lobehub/lobe-icons) 1.107.0 (MIT, see `LICENSE`). The license covers the files,
not the trademarks: check a maker's brand rules before publishing its logo. The Inkling 2 Mini symbol is traced from its launch page.
