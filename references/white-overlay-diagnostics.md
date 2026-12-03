# Diagnose covered artwork or missing holes

When a rendering shows an opaque white area, identify where it first appears. Compare the input SVG, the native file and a rendered preview at the same location.

1. Inspect the SVG paint order. A white fill may be the intended background or the outer contour of a region with holes. Inspect all subpaths and the fill rule before changing the paint.
2. In a PPTX, inspect the corresponding `a:custGeom` in `ppt/slides/slideN.xml`. Outer and inner contours can occupy the same geometry. Splitting a compound shape into individually filled contours can cover its holes.
3. If a geometry cache records previously split contours or a different input, start a fresh job from the SVG and use the default PowerPoint file writer. Preserve the original SVG for comparison.
4. Inspect group opacity and stacking order where multiple translucent regions overlap. Free-Svg removes only adjacent, identical opaque duplicates in the PowerPoint pipeline. A later repeated background may intentionally cover intervening shapes.

For live Illustrator drawing, check the current document, target layer, job group and last completed batch before resuming. If the whole application window is obscured, inspect open dialogs and host responsiveness. A canvas-only paint issue and an application-window issue need different diagnostics.
