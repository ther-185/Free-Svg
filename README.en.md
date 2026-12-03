# Free-Svg

<p align="center">
  <b>PNG figures → editable SVG → native PowerPoint shapes / Illustrator paths</b><br>
  <sub>Turn the lines, fills and labels of a bitmap back into objects you can still edit</sub>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/License-MIT-3DA639">
  <img alt="Offline" src="https://img.shields.io/badge/Runs-100%25%20Offline-6f42c1">
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-0078D6">
  <img alt="Output" src="https://img.shields.io/badge/Output-SVG%20%7C%20PPTX%20%7C%20AI-FF6F61">
  <img alt="Non-commercial" src="https://img.shields.io/badge/Use-Non--commercial-e05d44">
</p>

<p align="center">
  <a href="README.md">简体中文</a> · English
</p>

> 💡 **In one line**: an offline figure-vectorisation toolbox for your own machine — trace, restore labels, export an editable deck, all in one pass.

Free-Svg traces PNG figures into editable SVG files and exports them as native PowerPoint shapes or Illustrator paths. The tracer estimates colors, contours and shared boundaries from the input pixels. Filled regions retain their holes, and nearby details with the same paint can form edit groups. A text manifest can restore labels as editable text.

> 📌 In the commands below, `<skill-dir>` is the absolute path of the directory containing `SKILL.md`. Inputs and outputs still resolve against the current working directory, so you can call the scripts from anywhere.

## ✨ Highlights

| | Capability | What it does |
| :--: | --- | --- |
| 🎨 | Pixel-level tracing | Estimates colors, contours and shared boundaries; holes stay holes |
| 🧩 | Edit groups | Same-paint details become one group you can move or recolor, still selecting members |
| 🔤 | Label restore | Local OCR or a text manifest turns labels into real text, not traced geometry |
| 📊 | Native PPTX | Edit groups become native PowerPoint shape groups; PowerPoint need not be running |
| 🖋️ | Illustrator | Replayable path batches that keep their grouping |
| 🔌 | Offline | Once dependencies are ready, nothing leaves the machine |

## 🙏 Acknowledgements and usage notice

Free-Svg's pipeline stands on a published implementation, and its starting point is [yrui-cmd/cell_su7](https://github.com/yrui-cmd/cell_su7): **record every label and its coordinates first, erase only the text while keeping the artwork, verify the result, then trace paths and draw back to front in the original layer order, restoring the labels as editable objects**. That "record, erase, trace" ordering, the `text-manifest.json` contract, the single geometry cache shared by the PowerPoint and Illustrator backends, and the hard-won lessons about white backing plates and duplicated paths all trace back to the original author's published approach.

| Item | Relationship |
| --- | --- |
| Upstream | [yrui-cmd/cell_su7](https://github.com/yrui-cmd/cell_su7) (MIT) — a complete pipeline and implementation that rebuilds a figure as editable PowerPoint / Illustrator artwork |
| This project | Free-Svg — an offline, engineered take on that pipeline: local tracing, local OCR, no paid API, producing SVG / PPTX / AI |
| Boundary | Free-Svg is maintained independently. Report upstream issues upstream, and please do not attribute this project's issues to the original author |

**⚖️ A note on results**

> ⚠️ **Straight talk**: Free-Svg is not the same implementation as upstream but a different technical route built on the same idea — one that runs entirely offline. My own skills are limited, so it **does not match the original author's results**, and on a few figures it falls a little short.

🙌 **Compare and report**: If you hit a case where it clearly loses to upstream, open an [issue](https://github.com/ther-185/Free-Svg/issues/new/choose) with the input image — that comparison is the most useful feedback this project can get.

> 💛 If this approach saved you time, star the upstream repository too. Good public work deserves to be seen.

**📌 Usage notice**

> This is a non-profit public-interest project. Commercial sale or paid resale by any party is strictly prohibited; it is provided for technical reference only. When redistributing, credit the source and keep this acknowledgement section.

## 🚀 Installation and first use

Use Python 3.12 or later with the `venv` module. On macOS or Linux, use `python3` if that is the installed command. To install Free-Svg as a skill, give the directory that contains `SKILL.md` the name `free-svg` and place it where your host scans for skills, for example `.agents/skills/free-svg/` in a Codex project or `.claude/skills/free-svg/` in a Claude Code project. [Host installation and invocation](docs/agent-compatibility.md)

The first conversion installs the dependencies. All projects and skill copies for one user share a single environment: `%USERPROFILE%\.codex\venvs\free-svg` on Windows, or `~/.codex/venvs/free-svg` on macOS and Linux. After setup, conversion runs offline.

```bash
python "<skill-dir>/scripts/local_runtime.py"
```

The command prepares the environment and prints the paths of the interpreter, OCR tool and models. For an offline install, set `PIP_NO_INDEX=1` and point `PIP_FIND_LINKS` at a directory of wheels.

## 🔒 Pinned dependencies

Setup installs the dependencies declared in `requirements.txt`, using `requirements.lock` as constraints. Every direct dependency must have a pin within its declared range. The install receipt records the versions at setup time; setup and `--status` read the current distribution metadata from the venv.

```bash
python "<skill-dir>/scripts/local_runtime.py" --lock        # print pins derived from the current environment
python "<skill-dir>/scripts/local_runtime.py" --lock-write  # refresh requirements.lock
```

To maintain the lock, first prepare a compatible venv with a dedicated `FREE_SVG_HOME`. Both commands read that environment even if the old lock is stale, and neither installs dependencies. Only `--lock-write` replaces the lock, and only after validation succeeds. Missing, incompatible or ambiguous distributions leave the existing lock intact.

## 🩺 Read-only check and storage location

```bash
python "<skill-dir>/scripts/local_runtime.py" --status
```

The check creates no directories, runs no pip and acquires no lock. It reports `ready`, `environment_ready`, `tools_ready`, `pins_match` and `packages`.

To use a different storage location, set `FREE_SVG_HOME` to the same absolute path in every process that shares the runtime. The root contains `venvs/free-svg` and `skill-runtimes/free-svg`. Surrounding quotes and a leading `~` are expanded automatically; a relative path is rejected. In a preprovisioned session, set `FREE_SVG_NO_SETUP=1` to use only the prepared environment; an incomplete setup then produces a diagnostic.

## ⚡ Quick start

In any working directory, trace the bundled PNG, check the SVG structure and export an editable presentation.

```bash
python "<skill-dir>/scripts/free-svg.py" "<skill-dir>/examples/selftest/figure.png" out/figure.svg
python "<skill-dir>/scripts/validate_vector_svg.py" --svg out/figure.svg --report out/svg-report.json
python "<skill-dir>/scripts/run_from_svg.py" --input-svg out/figure.svg --output-root out/pptx
```

With an empty output directory, the results are `out/figure.svg` and `out/pptx/figure1/figure1.pptx`. PowerPoint does not need to be running to create the file. Supported SVG edit groups become native shape groups: you can move or recolor a group and still select an individual member.

| Artifact | What it holds |
| --- | --- |
| `out/figure.svg` | Editable vector artwork with geometry, grouping and paint intact |
| `out/pptx/figure1/figure1.pptx` | A deck made of native PowerPoint shapes |

## 🎛️ Tracing options

| Option | Effect |
| --- | --- |
| `--quality style` | Default preset. Estimates contour and palette budgets automatically; alternatives are `balanced`, `compact` and `fidelity`. |
| `--colors N`, `--faces N` | Set the palette budget and the face-pruning target. Detail recovery can change the final face count. |
| `--separate-fills` | Keep fitted fills individually selectable; skip final edit grouping and merging. |
| `--canvas auto`, `--canvas work` or `--canvas 1200x800` | Use the automatic canvas, the work canvas or an explicit size. Set `--work-pixels N` to limit tracing resolution separately. |
| `--native-gradients` | Allow fitted SVG gradients. Use the default flat fills for native PowerPoint or Illustrator export. |

For a batch, pass two directories, for example `python "<skill-dir>/scripts/free-svg.py" "<skill-dir>/examples/selftest" out/batch`. The tracer reads the PNGs directly inside the input directory and writes one SVG per basename. For a single file, `<skill-dir>/scripts/vectorize_png.py` or the Windows wrapper `<skill-dir>/scripts/vectorize-png.ps1` combines tracing and validation. [Full tracing options](docs/tracer.md)

## 🔤 Restore editable labels

For a labeled PNG, local OCR can produce a text-free copy, a text manifest, the labeled SVG and an editable PPTX in one run. RapidOCR and ONNX Runtime use the shared venv. Tools, models and caches live under `skill-runtimes/free-svg/` in the selected data root and remain available across working directories. The Windows PowerShell switch is `-Ocr`.

```bash
python "<skill-dir>/scripts/run_from_image.py" --ocr --input-image input.png --output-root out/labeled
```

To review detections first, run `python "<skill-dir>/scripts/prepare_ocr.py" --input-image input.png --output-dir out/review`. Compare scientific notation, subscripts and missed text with the image, then replace `--ocr` with `--reviewed-ocr out/review/text-manifest.json` to export the reviewed labels. For a separately prepared text-free PNG, use the text manifest workflow below.

Supply a text-free PNG and a manifest containing each label's content and baseline position on the original canvas. This example restores `Control` and `Treated` as PowerPoint text boxes.

```bash
python "<skill-dir>/scripts/run_from_image.py" --input-image "<skill-dir>/examples/selftest/figure.png" --text-manifest "<skill-dir>/examples/selftest/text.json" --output-root out/labeled
```

Inside the `figureN/` job directory, `figureN-vector.svg` holds the traced geometry, `figureN.svg` includes the restored text and `figureN.pptx` is the editable presentation. For an existing SVG, run `<skill-dir>/scripts/merge_live_text.py` directly. Text already painted into a PNG is traced as geometry by default. [Text manifest and coordinates](references/text-workflow.md)

## 🖋️ Illustrator

The command below prepares the geometry cache and checks the drawing batches. To draw live paths, open the target Illustrator document on Windows or macOS and rerun without `--dry-run`. Ordinary soft masks, filters and SVG gradients must first be converted to supported geometry. [Export options and supported features](references/backends.md)

```bash
python "<skill-dir>/scripts/run_illustrator.py" --input-svg out/figure.svg --output-root out/illustrator --job-name figure1 --dry-run
```

## 🧪 Development and tests

```bash
python "<skill-dir>/scripts/local_runtime.py" -- -m unittest discover -s "<skill-dir>/tests" -v
```

## 📚 Documentation map

| Document | Contents |
| --- | --- |
| [Host installation and invocation](docs/agent-compatibility.md) | Installing as a skill inside Codex, Claude Code and similar hosts |
| [Full tracing options](docs/tracer.md) | Presets, palette budgets and canvas control |
| [Text manifest and coordinates](references/text-workflow.md) | Coordinate and baseline rules for restored labels |
| [Export options and supported features](references/backends.md) | Limits of the PowerPoint and Illustrator backends |
| [SVG to Office](docs/svg-to-office.md) | Bringing an existing SVG into a deck |
| [Sample verification](docs/selftest.md) | End-to-end results for the bundled sample |

---

<p align="center">
  <sub>MIT Licensed · Non-profit public-interest project · Ideas and implementation from <a href="https://github.com/yrui-cmd/cell_su7">cell_su7</a></sub>
</p>

<p align="center">
  <a href="LICENSE">MIT license</a> · <a href="README.md">简体中文</a> · <a href="#free-svg">Back to top</a>
</p>
