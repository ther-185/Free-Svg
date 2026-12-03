---
name: free-svg
description: Trace PNG diagrams and scientific figures to editable SVG locally, restore editable labels from a text manifest, or export SVG as native PowerPoint shapes and Illustrator paths. 适用于 PNG 图示转 SVG、文字标签回填及可编辑 PPTX 导出。
---

# Free-Svg

Do not change the caller's working directory. In the commands below, replace `<skill-dir>` with the absolute directory containing the loaded `SKILL.md`, as reported by the host. Pass the script path as one argument. Relative image and output paths refer to the user's current workspace.

Use Python 3.12 or later. The default data root is `~/.codex`. The venv is under `venvs/free-svg`, and shared tools, models and the default pip cache are under `skill-runtimes/free-svg` in that root. Agents on the same OS and user account can reuse both. If `FREE_SVG_HOME` is set to an absolute root, use that root. Surrounding quotes and a leading `~` are expanded; relative values are rejected. Configure an alternative only when the user or deployment wants a separate location.

Setup installs the dependencies declared in `requirements.txt`, using `requirements.lock` as constraints. A stale or incompatible lock stops setup. Use `--status` to read the actual installed versions and detect ambiguous duplicate metadata. Maintainers can snapshot a prepared, compatible environment with `--lock` or `--lock-write` without installing packages.

For a sandbox or an unfamiliar installation, run `python "<skill-dir>/scripts/local_runtime.py" --status` to inspect readiness without provisioning. It reports `ready`, `environment_ready`, `tools_ready`, `pins_match` and the `packages` map, and creates no files or directories. Running the same script without arguments prepares the environment and reports its paths. Set `FREE_SVG_NO_SETUP=1` when only a prepared runtime may be used. See [Host setup and offline operation](docs/agent-compatibility.md) for discovery locations, quoting and writable paths.

| Requested output | Entry point |
| --- | --- |
| One traced SVG | `python "<skill-dir>/scripts/vectorize_png.py" --input-image input.png --output-svg out/figure.svg` traces and validates the file. |
| A directory of traced SVGs | `python "<skill-dir>/scripts/free-svg.py" inputs out/batch` processes PNGs directly inside `inputs`. For quality and palette controls, read [Tracing](docs/tracer.md). |
| SVG with editable labels | Use a text-free PNG or an existing traced SVG and a text manifest. Follow [Editable text](references/text-workflow.md) for baseline coordinates and paint order. |
| Original PNG with labels to recover | `python "<skill-dir>/scripts/run_from_image.py" --ocr --input-image input.png --output-root out/labeled` prepares a text-free copy and a text manifest, then traces and exports. Compare scientific notation and other detected labels with the source image. |
| Editable PowerPoint file | Run `python "<skill-dir>/scripts/run_from_image.py" --input-image input.png --output-root out/pptx` or `python "<skill-dir>/scripts/run_from_svg.py" --input-svg input.svg --output-root out/pptx`. |
| Editable Illustrator paths | Run `python "<skill-dir>/scripts/run_illustrator.py" --input-svg input.svg --output-root out/illustrator --job-name figure1`. Live drawing uses an open target document on Windows or macOS. Add `--dry-run` to verify cache preparation separately. |

The tracer estimates filled regions and strokes from the PNG. It keeps holes with their containing regions. Use the default `style` preset unless the user specifies a quality or budget. When the user needs separate fills, pass `--separate-fills` to the tracer or the single-file wrapper. For editable labels, record their coordinates on the original canvas, trace the text-free artwork and merge the manifest.

For job filenames, reuse of a traced SVG or delivery of only the requested artifact, see [Files and workflow](references/workflow.md). For an existing PowerPoint deck, Illustrator resume behavior or unsupported paints, see [Native export](references/backends.md).

Validate a final SVG with `python "<skill-dir>/scripts/validate_vector_svg.py" --svg out/figure.svg`. Check the reported `view_box`, `raster_node_count` and validation errors. When appearance matters, compare a rendering to the source, including fine strokes, holes and label placement. Report SVG validation, native file creation and desktop rendering according to the steps actually completed.
