# Model and provider icons

Every model card shows a logo from this folder, and the build picks it: the symbol in `models/` that has the model's name, else the logo in
`providers/` that has its maker's name. It compares file names first, then the `<title>` in each file, and ignores capitals, spaces and dots
(Z.ai finds `zai.svg`). To see every icon, run `python3 tools/build.py` and open `dist/icons/index.html`.

Size, position and color are automatic (`src/partials/fit-icon.js`). Never set them for one logo.

**No logo here?** The card shows a plain box and the build says so. To add one, save the maker's own one-color SVG in `providers/`,
named after the maker. The build rejects a file that has its own colors, gradients or outlines instead of filled shapes.

- `providers/`: company logos. They show on the cards, in the table and, drawn in 3D, on the red panel.
- `models/`: a symbol that belongs to one model, for a maker that has no logo. It shows wherever that model does.

The provider icons come from [Lobe Icons](https://github.com/lobehub/lobe-icons) 1.107.0 (MIT, see `LICENSE`). The license covers the files,
not the trademarks: check a maker's brand rules before publishing its logo. The Inkling 2 Mini symbol is traced from its launch page.
