from __future__ import annotations

if __name__ == "__main__":
    from local_runtime import enter_local_environment
    enter_local_environment()

import argparse
import re
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--prefix", default="figure", help="Output basename prefix")
    parser.add_argument("--reserve", action="store_true", help="Atomically create the chosen job directory")
    args = parser.parse_args()
    if args.reserve and (Path(args.prefix).name != args.prefix or args.prefix in (".", "..")):
        parser.error("Reservation requires a basename prefix")

    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    pattern = re.compile(rf"^{re.escape(args.prefix)}(\d+)(?:\.|$)", re.IGNORECASE)
    used: set[int] = set()
    for path in root.rglob("*"):
        match = pattern.match(path.name)
        if match:
            used.add(int(match.group(1)))

    next_number = max(used, default=0) + 1
    while True:
        name = f"{args.prefix}{next_number}"
        if args.reserve:
            try:
                (root / name).mkdir()
            except FileExistsError:
                next_number += 1
                continue
        print(name)
        break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
