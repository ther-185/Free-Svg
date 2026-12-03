# Inputs and outputs

`<skill-dir>` below is the absolute directory containing `SKILL.md`. Free-Svg selects its interpreter automatically; relative input and output paths resolve against the caller's working directory, so every command works from any project folder.

| Starting point | Requested result | Command |
| --- | --- | --- |
| PNG | Traced SVG and structural validation | `python "<skill-dir>/scripts/vectorize_png.py" --input-image input.png --output-svg out/figure.svg` |
| Directory of PNGs | One SVG per PNG | `python "<skill-dir>/scripts/free-svg.py" inputs out/batch` |
| Traced SVG and text manifest | Final SVG with editable text | `python "<skill-dir>/scripts/merge_live_text.py" --input-svg out/figure.svg --text-manifest labels.json --output-svg out/labeled.svg` |
| Final SVG | Native PowerPoint shapes and text | `python "<skill-dir>/scripts/run_from_svg.py" --input-svg out/labeled.svg --output-root out/pptx` |
| Text-free PNG and text manifest | Traced SVG, final SVG and PPTX | `python "<skill-dir>/scripts/run_from_image.py" --input-image input.png --text-manifest labels.json --output-root out/pptx` |

The image-to-PowerPoint entry creates `figureN/` with the traced SVG (`figureN-vector.svg`), final SVG (`figureN.svg`) and presentation (`figureN.pptx`). With a text manifest, the directory also holds `text-manifest.json`. Without a manifest, the program copies the traced SVG to the final SVG. For an existing SVG, the export job uses that SVG as input and saves the new presentation alongside the job cache. Concurrent unnamed jobs reserve distinct `figureN` directories.

When only a label changes, merge again from the traced SVG and rerun the relevant export. A changed source SVG requires a new cache or job directory. For an editable drawing in Illustrator, see [Native export](backends.md). For label coordinates, see [Editable text](text-workflow.md).
