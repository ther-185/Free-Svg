# Sample verification

These commands run from any working directory. Here `<skill-dir>` is the absolute directory containing `SKILL.md`, and `out/` is created in the current one. Each entry point locates the per-user Free-Svg environment. The bundled image [figure.png](../examples/selftest/figure.png) is a PNG rendering of [raw.svg](../examples/selftest/raw.svg) on a white background. Both use a 600 × 400 canvas. The [text manifest](../examples/selftest/text.json) contains two labels on that canvas.

## Exercise the tracer

```bash
python "<skill-dir>/scripts/vectorize_png.py" --input-image "<skill-dir>/examples/selftest/figure.png" --output-svg out/check/traced.svg
python "<skill-dir>/scripts/validate_vector_svg.py" --svg out/check/traced.svg --report out/check/traced-report.json
```

Check for `status: PASS`, a 600 × 400 `view_box` and a `raster_node_count` of 0. Geometry without stable element IDs can produce warnings.

## Check editable objects

Use the supplied SVG directly to test text placement and export independently of tracing.

```bash
python "<skill-dir>/scripts/merge_live_text.py" --input-svg "<skill-dir>/examples/selftest/raw.svg" --text-manifest "<skill-dir>/examples/selftest/text.json" --output-svg out/check/labeled.svg
python "<skill-dir>/scripts/run_from_svg.py" --input-svg out/check/labeled.svg --output-root out/check/pptx
python "<skill-dir>/scripts/run_illustrator.py" --input-svg out/check/labeled.svg --output-root out/check/illustrator --job-name figure1 --dry-run
```

Compare the labeled SVG with the [expected SVG](../examples/selftest/expected/master.svg). The baseline anchors for `Control` and `Treated` are (72, 106) and (440, 318). In a fresh output directory, `out/check/pptx/figure1/figure1.pptx` contains three native custom geometries, two text boxes and zero picture objects. The Illustrator dry run reports five objects and one batch.

## Inspect the environment

```bash
python "<skill-dir>/scripts/local_runtime.py" --status
```

`--status` is read-only: it creates no directories and runs no installer. Compare `environment_ready`, `tools_ready`, `pins_match` and the `packages` map against the prepared runtime.

## Run the regression tests

```bash
python "<skill-dir>/scripts/local_runtime.py" -- -m unittest discover -s "<skill-dir>/tests" -v
```

Tests cover concurrent setup, in-place updates, read-only lock preview, lock regeneration after an intentional upgrade, incompatible pins, live version drift and duplicate metadata. The Windows ACL test denies writes throughout the skill, profile and runtime trees, checks existing files and their parent directories, then runs a prepared worker. The POSIX test uses filesystem modes and a non-root user.

OCR tests run recognition from two working directories with network access blocked and verify that the model files and environment receipt keep their timestamps. The tool repair test removes a published asset and checks that setup restores it in the existing environment.
