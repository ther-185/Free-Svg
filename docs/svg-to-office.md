# SVG geometry in PowerPoint and Illustrator

The native exporters convert SVG geometry to editable objects. Use the [export commands](../references/backends.md) for supported inputs, options and host requirements.

## Geometry cache

`scripts/prepare_geometry_cache.py` prepares PowerPoint drawing data. `scripts/prepare_illustrator_cache.py` prepares the corresponding Illustrator cache and playback state. Each cache records the source SVG hash, `viewBox`, job identifier, batch settings and ordered geometry or text objects.

Transforms are applied to control points. Paths store closed or open subpaths with anchors and incoming and outgoing handles. Quadratic curves are converted to cubic curves for output. A compound region keeps its outer contour and hole contours together. Multiple parts can represent different fill and stroke opacities on one source object.

`scripts/native_fill.py` handles full-canvas rectangular clipping in drawing coordinates. Geometry that intersects the clip boundary is cut there. For the tracer's full-canvas grayscale texture masks, the converter partitions painted areas and applies opacity to the assembled group. This preserves overlap inside translucent artwork. General gradient paints, filters, patterns, embedded images and more complex masks require separate preparation.

## PowerPoint file writer

`scripts/draw_ppt_ooxml.py` saves native custom geometry (`a:custGeom`) and editable text boxes. A filled shape with a hole uses multiple closed contours in one object. For `evenodd` fills, the writer converts the filled area into winding-oriented contours. When the original also has a stroke, the outline can be stored as a second drawing path within the same object.

Stroke widths, caps and joins are written to DrawingML. Isolated opacity groups apply alpha after their members are painted. Objects keep their drawing order. The PowerPoint pipeline's duplicate pass removes only adjacent, exactly matching opaque geometry. Later objects covering earlier objects retain their place in the stack.

## Illustrator drawing

The cached Illustrator runtime creates native paths, compound paths and text frames in a named job group. Drawing is divided into batches to limit work per host call and support resuming. Ordinary batches contain 20–50 objects. Complex geometry, small drawings and the point budget affect the partition. Use the persisted state for the same document and layer. See the [platform contract](../references/platform-contract.json) for configured values.

## Inspecting the export

A PPTX is a ZIP archive. In `ppt/slides/slideN.xml`, inspect `a:custGeom` for paths, `a:t` for editable text and `p:pic` for picture objects. The [sample verification](selftest.md) shows how to reproduce the path and text counts from a bundled drawing. A generated cache or a structural check establishes what was prepared or written. Render the saved file in the target application to assess its appearance.
