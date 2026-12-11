"""Command-line entry point: `phork --world path/to/world.json`."""

from __future__ import annotations

import argparse
from pathlib import Path

from phork.engine import Game
from phork.engine.verbs import describe_room
from phork.model import load_world

DEFAULT_WORLD = Path(__file__).parent / "data" / "world.json"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="phork")
    ap.add_argument("--world", type=Path, default=DEFAULT_WORLD)
    args = ap.parse_args(argv)

    if not args.world.exists():
        ap.error(f"world file not found: {args.world} (world ingestion is not implemented yet)")

    game = Game(load_world(args.world))
    print(describe_room(game))
    while not game.finished:
        try:
            line = input("\n> ")
        except EOFError:
            break
        print(game.execute(line))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
