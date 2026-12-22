"""`python -m phork.mapgen [--out docs/maps]`: write every panel as SVG."""

from __future__ import annotations

import argparse
from pathlib import Path

from phork.mapgen.render import load_layout, render_all
from phork.model import load_world

DEFAULT_WORLD = Path(__file__).parent.parent / "data" / "world.json"
DEFAULT_OUT = Path(__file__).parent.parent.parent.parent / "docs" / "maps"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="phork.mapgen")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, svg in render_all(load_world(DEFAULT_WORLD), load_layout()).items():
        (args.out / name).write_text(svg, encoding="utf-8")
        print(f"wrote {args.out / name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
