"""Command-line entry point: `phork [--world path/to/world.json]`."""

from __future__ import annotations

import argparse
from pathlib import Path

from phork.engine import Game
from phork.engine.registry import MissingAction
from phork.model import load_world

DEFAULT_WORLD = Path(__file__).parent / "data" / "world.json"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="phork")
    ap.add_argument("--world", type=Path, default=DEFAULT_WORLD)
    args = ap.parse_args(argv)

    game = Game(load_world(args.world))
    print(game.begin())
    while not game.finished:
        try:
            line = input("\n> ")
        except EOFError:
            break
        try:
            print(game.execute(line))
        except MissingAction as missing:
            print(f"[not ported yet: {missing}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
