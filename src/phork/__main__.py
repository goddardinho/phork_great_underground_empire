"""Command-line entry point: `phork [--world path/to/world.json]`."""

from __future__ import annotations

import argparse
import getpass
from pathlib import Path

from phork.engine import Game
from phork.engine.registry import MissingAction
from phork.engine.services import DirectoryStore, EndOfInput
from phork.model import load_world

DEFAULT_WORLD = Path(__file__).parent / "data" / "world.json"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="phork")
    ap.add_argument("--world", type=Path, default=DEFAULT_WORLD)
    ap.add_argument(
        "--files", type=Path, default=Path.cwd(), help="where saves and scripts are kept"
    )
    args = ap.parse_args(argv)

    def ask(text: str) -> str:
        """A question in the middle of a command: show what the game has said, read the answer."""
        print(text, end="")
        try:
            return input()
        except EOFError:
            raise EndOfInput from None

    game = Game(
        load_world(args.world),
        store=DirectoryStore(args.files),
        reader=ask,
        user=getpass.getuser().upper(),
    )
    print(game.begin())
    while not game.finished:
        try:
            line = input("\n> ")
        except EOFError:
            break
        try:
            print(game.execute(line))
        except MissingAction as missing:
            if missing.output:
                print(missing.output)
            print(f"[not ported yet: {missing}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
