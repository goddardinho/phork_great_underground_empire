"""`python -m phork.mapgen [--out docs/maps] [panel ...]`: write the panels as SVG (all of them if
none is named)."""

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
    ap.add_argument("panels", nargs="*", help="the ids of the panels to write, such as maze")
    args = ap.parse_args(argv)
    maps = render_all(load_world(DEFAULT_WORLD), load_layout())
    unknown = [p for p in args.panels if f"{p}.svg" not in maps]
    if unknown:
        known = ", ".join(name[:-4] for name in maps)
        ap.error(f"no such panel: {', '.join(unknown)} (the panels are {known})")
    args.out.mkdir(parents=True, exist_ok=True)
    for name, svg in maps.items():
        if args.panels and name[:-4] not in args.panels:
            continue
        (args.out / name).write_text(svg, encoding="utf-8")
        print(f"wrote {args.out / name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
