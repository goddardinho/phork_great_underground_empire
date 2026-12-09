from __future__ import annotations

from pathlib import Path

from phork.engine import Game
from phork.model import load_world

FIXTURES = Path(__file__).parent / "fixtures"


def make_game(name: str = "mini_world.json") -> Game:
    return Game(load_world(FIXTURES / name))
