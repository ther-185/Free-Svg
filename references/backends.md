# Native export

`<skill-dir>` below is the absolute directory containing `SKILL.md`. Inputs and outputs resolve against the current working directory.

## PowerPoint

Use `python "<skill-dir>/scripts/run_from_svg.py" --input-svg figure.svg --output-root out/pptx`. The default writer creates an editable `.pptx` using DrawingML on Windows, macOS or Linux. PowerPoint itself is optional for file creation.

To add a drawing to a saved deck, supply `--input-pptx existing.pptx`. Use `--slide-index 0` to append a slide or a one-based slide number to draw on an existing slide. The new deck is written in the output job directory. For simpler paths, an optional Windows COM backend draws into an open PowerPoint or WPS session. Prefer the file writer for compound holes and isolated opacity groups.

SVG groups marked with `data-free-svg-faces` become native PowerPoint groups. Select the group to move or recolor it, or select a child shape to edit just that member. A child that inherits the group color uses DrawingML group fill. A child with its own color retains that paint. The cache records edit membership separately from opacity and keeps adjacent shapes in different groups distinct.

## Illustrator

```bash
python "<skill-dir>/scripts/run_illustrator.py" --input-svg figure.svg --output-root out/illustrator --job-name figure1 --dry-run
```

The dry run prepares the geometry cache and reports object and batch counts. To draw the artwork, open the target Illustrator document and rerun without `--dry-run`. Windows uses Illustrator 2026 (major version 30 or later) with COM. macOS uses Apple Events and the installed Illustrator application. The host may ask for Automation access. Desktop rendering on macOS has not been verified for this package.

For PNG input, `python "<skill-dir>/scripts/run_from_image.py" --application ai --input-image input.png --output-root out/illustrator` runs the trace first. Supply `--text-manifest labels.json` when the input is text-free and needs editable labels.

Keep the target document, layer and cache together when resuming a drawing. When the source changes, use a new job name or output directory. Batch and cache defaults are recorded in the [platform contract](platform-contract.json).

## Supported SVG geometry

Native export accepts paths, rectangles, circles, ellipses, lines, polylines, polygons and supported SVG text. Filled regions keep their holes. The PPTX writer normalizes SVG `evenodd` fills and stores stroke geometry separately within the same object when needed. The cached backends handle full-canvas rectangular clips and the tracer's grayscale texture masks.

For files containing SVG gradients, arbitrary masks, filters, patterns or embedded images, prepare the artwork as supported geometry first. SVG-only tracing can retain supported fitted native gradients. [Geometry details](../docs/svg-to-office.md) · [Diagnosing missing holes](white-overlay-diagnostics.md)
