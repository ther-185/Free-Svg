# Using Free-Svg from another agent

Free-Svg takes ordinary filesystem paths and runs Python subprocesses on the execution host. Its conversion commands do not require an agent SDK or account. Skill discovery, shell access and the files actually available in a local or cloud session depend on the host.

## Install the skill

Install the **whole directory** as `free-svg`, keeping `SKILL.md`, `requirements.txt`, `scripts/` and the supporting files at the same relative locations as in this repository. The installed directory name must match the frontmatter name. The Git checkout can keep the name `Free-Svg` for direct CLI use. The standard manifest is `SKILL.md`. Codex also uses the optional UI metadata in `agents/openai.yaml`. [Agent Skills specification](https://agentskills.io/specification)

| Local host | Example project installation | Discovery reference |
| --- | --- | --- |
| Codex | `.agents/skills/free-svg/` | [Codex skill locations](https://developers.openai.com/codex/skills) |
| Claude Code | `.claude/skills/free-svg/` | [Claude Code skills](https://code.claude.com/docs/en/skills) |
| DeepSeek Harness | `.dsh/skills/free-svg/` or `.agents/skills/free-svg/` | [DSH filesystem provider](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/skills.md) |
| GitHub Copilot CLI and supported agent surfaces | `.github/skills/free-svg/` or `.agents/skills/free-svg/` | [GitHub Copilot agent skills](https://docs.github.com/en/copilot/concepts/customizations/agent-skills) |
| Cursor with Agent Skills support | `.cursor/skills/free-svg/` | [Cursor Agent Skills](https://prod.cursor.com/changelog/2-4) |
| Cline with Skills enabled | `.cline/skills/free-svg/` | [Cline skills](https://docs.cline.bot/customization/skills) |
| Windsurf / Devin Local, depending on release | `.windsurf/skills/free-svg/` (compatibility location in the current guide) | [Local skills and locations](https://docs.devin.ai/desktop/devin-local/customizations) |

Use the host's skill picker or invocation syntax. For a shell-capable runner without skill discovery, invoke the Python entry directly. Cloud and remote sessions need their own accessible skill files, interpreter and storage on the execution host.

## Run from a workspace

Resolve the script against the installed skill directory and keep the shell in the project directory. The examples below assume the skill is installed at the shown location and `input.png` is in the current workspace. Substitute the directory your host actually loaded.

```powershell
$skillDir = Join-Path $env:USERPROFILE '.agents/skills/free-svg'
python (Join-Path $skillDir 'scripts/vectorize_png.py') --input-image input.png --output-svg out/figure.svg
```

```sh
skill_dir="$HOME/.claude/skills/free-svg"
python3 "$skill_dir/scripts/vectorize_png.py" --input-image input.png --output-svg out/figure.svg
```

Automatically named image and PowerPoint export jobs reserve distinct `figureN` directories when started concurrently. For independent jobs using explicit filenames or `--job-name`, choose different destinations. Reuse an explicit Illustrator job name for a continuation of the same drawing.

For machine-driven Python CLI calls, decode captured output as UTF-8, check the exit status and read the requested entry point's result. High-level exporters can print progress from child commands before their final JSON receipt.

## Share or relocate the runtime

By default the data root is `~/.codex`. Existing installations keep their venv at `venvs/free-svg`, and their tools, OCR models and default pip cache at `skill-runtimes/free-svg` beneath that root. Changing agents, workspaces or bootstrap Python does not select a new environment. The target venv must still start with a supported Python.

If a sandbox or administrator provides a different persistent volume, set `FREE_SVG_HOME` to its **absolute root path** in the process that runs Free-Svg; the same two subdirectories are created beneath it. Quotes and a leading `~` are expanded before the absolute-path check, so a pasted `"~/.agent-data"` works, while a relative value is rejected. An empty or unset value selects the default. A new empty root counts as a new installation. Point compatible agents on the same OS and account at the same root, and keep releases with incompatible dependency lists or OCR tools in separate roots. Windows and WSL also need separate roots because their Python binaries and wheels differ. Skill files and runtime data can live on separate volumes.

```powershell
$env:FREE_SVG_HOME = '<absolute data root>'
python (Join-Path $skillDir 'scripts/local_runtime.py') --status
```

```sh
export FREE_SVG_HOME='<absolute data root>'
python3 "$skill_dir/scripts/local_runtime.py" --status
```

## Pin the dependency set

`requirements.txt` declares direct dependencies. Setup supplies the lock to pip as constraints and checks that every declared distribution has a compatible pin. `--status` reads the actual versions in the selected venv. `packages_source` is `probe` on success; `package_error` reports unreadable or duplicate metadata. Transitive versions in the receipt are a snapshot of that installation.

```bash
python "$skill_dir/scripts/local_runtime.py" --lock        # print pins derived from the current environment
python "$skill_dir/scripts/local_runtime.py" --lock-write  # rewrite requirements.lock
```

To update the lock, install your intended versions into a dedicated maintainer venv first. `--lock` prints their direct pins. `--lock-write` atomically writes them only if they satisfy `requirements.txt`. Both commands skip normal setup and ignore the previous lock. Without a lock, ordinary setup installs the declared ranges.

For example, after editing the requirements in a checkout, resolve its dedicated maintainer venv with the read-only status command, then invoke that interpreter directly. For an already prepared venv that has pip, the PowerShell sequence is:

```powershell
$runtime = Join-Path $skillDir 'scripts/local_runtime.py'
$worker = (python $runtime --status | ConvertFrom-Json).python
& $worker -m pip install -r (Join-Path $skillDir 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
python $runtime --lock
# After reviewing the proposed pins:
python $runtime --lock-write
```

## Prepare a restricted session

1. Run `local_runtime.py --status` to inspect the selected paths. Parse the JSON `ready`, `environment_ready`, `tools_ready`, `pins_match` and `lock_error` fields. A successful inspection can report `ready: false`. Inspection does not install, repair or create the storage directory.
2. Before a restricted job, run `local_runtime.py` without arguments using a writable root. First installation uses the configured pip source. For offline setup, supply compatible wheels for all dependencies with `PIP_NO_INDEX=1` and `PIP_FIND_LINKS`, or put them in `skill-runtimes/free-svg/cache/wheels/` under the data root. Allow the initial setup to finish before applying a short per-job timeout.
3. In the job process, set `FREE_SVG_NO_SETUP=1` to require the prepared environment. A missing dependency or unpublished tool then produces a setup error before any installation or repair. Normal mode can republish missing OCR tools or models from a complete venv without invoking pip. Keep workspace outputs and the OS temporary directory writable during conversion.

The status check verifies the worker interpreter, install receipt, pinned versions and published tool inventory. Use [the fixture conversion](selftest.md) to verify actual image processing. Native PPTX writing runs through Python. Live Illustrator drawing on the desktop additionally requires a supported local application and bridge; the `--dry-run` command only prepares the geometry cache. See [Native backends](../references/backends.md) for supported paints and resume behavior.
