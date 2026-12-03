# PNG tracing

`<skill-dir>` below is the absolute directory containing `SKILL.md`; inputs and outputs resolve against the current working directory.

The tracer at `<skill-dir>/scripts/free-svg.py` estimates paint regions and fits vector boundaries from the PNG. It checks proposed changes against the source before merging thin colored strokes or retinting pale regions. On dense material it can compare a balanced partition with a separately fitted conservative candidate. These comparisons use the input image and local SVG renders.

## Commands

| Operation | Command |
| --- | --- |
| Trace one PNG | `python "<skill-dir>/scripts/free-svg.py" "<skill-dir>/examples/selftest/figure.png" out/figure.svg` |
| Trace a directory | `python "<skill-dir>/scripts/free-svg.py" "<skill-dir>/examples/selftest" out/batch` |
| Trace and validate | `python "<skill-dir>/scripts/vectorize_png.py" --input-image "<skill-dir>/examples/selftest/figure.png" --output-svg out/figure.svg` |
| Trace and validate from PowerShell | `powershell -File "<skill-dir>\scripts\vectorize-png.ps1" -InputImage "<skill-dir>\examples\selftest\figure.png" -OutputSvg out\figure.svg` |

The direct CLI accepts PNG data and reads one directory level in batch mode. The single-file wrappers resolve the bundled tracer relative to their own location and validate its output. All Python entry points use the [shared runtime](agent-compatibility.md#share-or-relocate-the-runtime). In PowerShell, `-PythonExe` selects the interpreter that starts environment setup.

## Options

| Tracer option | PowerShell option | Effect |
| --- | --- | --- |
| `--quality` | `-Quality` | Choose `style` (default), `balanced`, `compact` or `fidelity`. |
| `--separate-fills` | `-SeparateFills` | Skip final edit grouping and merging. |
| `--canvas` | `-Canvas` | Use `auto`, `work` or an explicit `WxH` size. |
| `--work-pixels N` | `-WorkPixels N` | Set a positive pixel budget for the tracing grid. |
| `--colors N` | `-Colors N` | Set the palette budget from 1 to 512. |
| `--faces N` | `-Faces N` | Set the face-pruning target to 2 or more. |
| `--budget-colors X`, `--budget-faces X` | `-BudgetColors X`, `-BudgetFaces X` | Multiply the estimated palette or face budget by a positive value. |
| `--scale N` | `-Scale N` | Set supersampling to 2, 3 or 4. |
| `--native-gradients` | `-NativeGradients` | Allow fitted linear or radial gradients in SVG output. |
| `--svg11-doctype` | `-Svg11Doctype` | Include the public SVG 1.1 doctype in the XML prolog. |
| `--keep-entities` | `-KeepEntities` | Serialize path-data newlines as XML entities. |

## Geometry and editability

The tracer fits paths before writing them. A filled shape can hold an outer contour and several holes. Where an opaque inset covers another paint, the writer can cut the inset silhouette out of the surrounding face and use a narrow shared stroke to preserve the rendered edge.

The default representation can group nearby fragments with compatible paint and drawing order. A generated group carries `data-free-svg-faces` and can become a native PowerPoint group. A fitted compound path remains one shape with its subpaths. Choose `--separate-fills` when the last grouping or merging step would interfere with individual editing. See [PowerPoint and Illustrator export](../references/backends.md) for supported paints and resume behavior.

The working grid and exported canvas can have different dimensions. Read the final SVG's `viewBox` when positioning overlays. A text manifest records coordinates against the original image. [Text coordinates](../references/text-workflow.md) · [Sample verification](selftest.md)
