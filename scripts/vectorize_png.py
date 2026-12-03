#!/usr/bin/env python3
"""Trace a PNG with Free-Svg and validate the resulting SVG."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
if __name__ == "__main__":
    from local_runtime import enter_local_environment
    enter_local_environment()

DEFAULT_TRACER = Path(__file__).resolve().with_name("free-svg.py")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-image", required=True, type=Path)
    parser.add_argument("--output-svg", required=True, type=Path)
    parser.add_argument("--tracer", type=Path, default=DEFAULT_TRACER)
    parser.add_argument("--quality", choices=["style", "balanced", "compact", "fidelity"], default="style")
    parser.add_argument("--native-gradients", action="store_true")
    parser.add_argument("--canvas", metavar="auto|work|WxH", help="Output SVG canvas")
    parser.add_argument("--work-pixels", type=int, help="Tracing grid pixel limit")
    parser.add_argument("--separate-fills", action="store_true", help="Keep individual fill objects")
    parser.add_argument("--svg11-doctype", action="store_true", help="Include the SVG 1.1 doctype")
    parser.add_argument("--colors", type=int)
    parser.add_argument("--faces", type=int)
    parser.add_argument("--scale", type=int, choices=[2, 3, 4])
    parser.add_argument("--budget-faces", type=float)
    parser.add_argument("--budget-colors", type=float)
    parser.add_argument("--keep-entities", action="store_true")
    args = parser.parse_args()

    scripts = Path(__file__).resolve().parent
    tracer = args.tracer.expanduser().resolve()
    if not tracer.is_file():
        raise SystemExit(f"Tracer not found: {tracer}")
    validator = scripts / "validate_vector_svg.py"
    if not validator.is_file():
        raise SystemExit(f"Missing runtime file: {validator}")

    image = args.input_image.expanduser().resolve()
    if not image.is_file():
        raise SystemExit(f"Input image not found: {image}")
    output = args.output_svg.expanduser().resolve()
    if output.suffix.lower() != ".svg":
        raise SystemExit("--output-svg must end with .svg")
    output.parent.mkdir(parents=True, exist_ok=True)

    command = [
        sys.executable, "-X", "utf8", str(tracer), str(image), str(output),
        "--quality", args.quality,
    ]
    if args.native_gradients:
        command.append("--native-gradients")
    if args.separate_fills:
        command.append("--separate-fills")
    if args.svg11_doctype:
        command.append("--svg11-doctype")
    for flag, value in (
        ("--canvas", args.canvas),
        ("--work-pixels", args.work_pixels),
        ("--colors", args.colors),
        ("--faces", args.faces),
        ("--scale", args.scale),
        ("--budget-faces", args.budget_faces),
        ("--budget-colors", args.budget_colors),
    ):
        if value is not None:
            command.extend([flag, str(value)])
    if args.keep_entities:
        command.append("--keep-entities")

    subprocess.run(command, check=True)
    if not output.is_file():
        raise SystemExit(f"Tracer produced no SVG: {output}")
    subprocess.run(
        [sys.executable, "-X", "utf8", str(validator), "--svg", str(output)],
        check=True,
    )
    print(json.dumps({
        "ok": True,
        "tracer": str(tracer),
        "output_svg": str(output),
        "quality": args.quality,
    }, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
