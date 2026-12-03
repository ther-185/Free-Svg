# Editable text

`<skill-dir>` below is the absolute directory containing `SKILL.md`; inputs and outputs resolve against the current working directory.

For a labeled PNG, use `prepare_ocr.py` to produce `text-free.png` and `text-manifest.json` locally. The manifest records each detection's polygon and confidence, along with the source dimensions and a source hash. Check the text-free copy for residual glyphs and lines that cross a label. When revising a detection polygon, set the entry's `refit` field to `true` to recompute its font size and baseline. Manual baseline and style edits otherwise survive re-export. A reviewed OCR manifest is paired with the original PNG via `--reviewed-ocr`; `--text-manifest` is for an already text-free input.

Trace artwork and restore labels separately when the user needs to edit the wording in SVG, PowerPoint or Illustrator. For a geometric trace alone, labels can remain in the input. An existing SVG with editable `<text>` elements can go directly to native export.

## Prepare the source

1. Record each label against the original canvas. Capture its text, baseline anchor, alignment, font, size, color, rotation and paint order. Keep its bounding box for comparison.
2. Prepare a text-free copy on the same canvas. Inspect the cleared areas against the original, especially arrows, legend swatches, lines and textures that cross the label area. Free-Svg takes this prepared artwork as input.
3. Trace the copy and merge the manifest. Inspect the final labels in the intended application, where font availability and metrics affect their appearance. Work from the traced SVG again if the wording or position changes.

## Manifest fields

Use UTF-8 JSON with `"schema_version": "1.0"` and a `text_elements` array. Each entry needs a unique `id`, its `content` and an `x`/`y` anchor. Use the complete [two-label sample](../examples/selftest/text.json) or the [manifest example](../examples/text-manifest.sample.json) as a starting point.

| Field | Meaning |
| --- | --- |
| `source_canvas.width`, `source_canvas.height` | Dimensions of the original image in pixels. Required for pixel coordinates. |
| `coordinate_space` | `pixels` for source pixels, `normalized` for fractions of the canvas or `svg` for SVG user units. Defaults to `normalized`. |
| `x`, `y` | Text anchor and baseline. Pixel and normalized positions are mapped to the actual SVG `viewBox`, including its origin. |
| `source_bbox` | Original label bounds in the order left, top, width, height. Used for visual comparison. |
| `font_family`, `font_size`, `font_size_space` | Font settings. With pixel coordinates, use `pixels` for original font size. A normalized font size is a fraction of the canvas height. |
| `text_anchor`, `rotation`, `line_height` | Horizontal anchor (`start`, `middle` or `end`), rotation in degrees and multiline line-height multiplier. |
| `paint_order` | Insertion position among the SVG root's children. Large values put the label above existing geometry. |

```bash
python "<skill-dir>/scripts/merge_live_text.py" --input-svg "<skill-dir>/examples/selftest/raw.svg" --text-manifest "<skill-dir>/examples/selftest/text.json" --output-svg out/labeled.svg
python "<skill-dir>/scripts/validate_vector_svg.py" --svg out/labeled.svg
```

A multi-line label produces a group of editable text lines. The independent `validate_manifest.py` utility expects a scene manifest with drawable objects. Use `merge_live_text.py` to validate and apply the text manifest described here.
