#!/usr/bin/env python3
"""Trace a PNG, optionally restore editable text, and export to PowerPoint or Illustrator."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
if __name__ == "__main__":
    from local_runtime import enter_local_environment
    enter_local_environment()


def run(*args: str):
    subprocess.run([sys.executable, *args], check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--application", choices=["ppt", "ai"], default="ppt")
    parser.add_argument("--input-image", required=True, type=Path)
    labels = parser.add_mutually_exclusive_group()
    labels.add_argument("--text-manifest", type=Path, help="Recorded original text; input image must already be text-free")
    labels.add_argument("--ocr", action="store_true", help="Recognize editable text and clean a copy of the original PNG")
    labels.add_argument("--reviewed-ocr", type=Path, help="Apply a reviewed OCR manifest to the original PNG")
    parser.add_argument("--output-root", required=True, type=Path)
    parser.add_argument("--input-pptx", type=Path)
    parser.add_argument("--slide-index", type=int, default=0)
    parser.add_argument("--tracer", type=Path, help="Override the local raster tracer")
    parser.add_argument("--quality", choices=["style", "balanced", "compact", "fidelity"], default="style")
    args = parser.parse_args()
    scripts = Path(__file__).resolve().parent
    allocator = scripts / "allocate_figure_name.py"
    base_name = subprocess.check_output(
        [sys.executable, str(allocator), "--root", str(args.output_root.resolve()), "--reserve"], text=True
    ).strip().splitlines()[-1]
    job = args.output_root.resolve() / base_name
    job.mkdir(parents=True, exist_ok=True)
    trace_input = args.input_image.resolve()
    if args.ocr or args.reviewed_ocr:
        prepare = [str(scripts / "prepare_ocr.py"), "--input-image", str(trace_input), "--output-dir", str(job)]
        if args.reviewed_ocr:
            prepare.extend(["--reviewed-manifest", str(args.reviewed_ocr.resolve())])
        run(*prepare)
        trace_input = job / "text-free.png"
        args.text_manifest = job / "text-manifest.json"
    elif args.text_manifest:
        recorded_manifest = job / "text-manifest.json"
        shutil.copyfile(args.text_manifest.resolve(), recorded_manifest)
        args.text_manifest = recorded_manifest

    raw_svg = job / f"{base_name}-vector.svg"
    master_svg = job / f"{base_name}.svg"
    vector_command = [
        str(scripts / "vectorize_png.py"),
        "--input-image", str(trace_input),
        "--output-svg", str(raw_svg),
        "--quality", args.quality,
    ]
    if args.tracer:
        vector_command.extend(["--tracer", str(args.tracer.resolve())])
    run(*vector_command)
    if args.text_manifest:
        run(str(scripts / "merge_live_text.py"), "--input-svg", str(raw_svg),
            "--text-manifest", str(args.text_manifest.resolve()), "--output-svg", str(master_svg))
    else:
        shutil.copyfile(raw_svg, master_svg)
    command = [str(scripts / ("run_from_svg.py" if args.application == "ppt" else "run_illustrator.py")),
               "--input-svg", str(master_svg), "--output-root", str(args.output_root.resolve()), "--job-name", base_name]
    if args.application == "ppt":
        command.extend(["--slide-index", str(args.slide_index)])
        if args.input_pptx:
            command.extend(["--input-pptx", str(args.input_pptx.resolve())])
    elif args.input_pptx:
        raise ValueError("--input-pptx only applies to PowerPoint")
    run(*command)
    print(json.dumps({"ok": True, "base_name": base_name, "master_svg": str(master_svg)}, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
