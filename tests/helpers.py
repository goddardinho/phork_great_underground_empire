from __future__ import annotations

import random
from pathlib import Path

from phork.engine import Game
from phork.model import load_world

WORLD_PATH = Path(__file__).parent.parent / "src" / "phork" / "data" / "world.json"
MDL_DIR = Path(__file__).parent.parent / "zork_mtl_source"


def make_game(seed: int = 0) -> Game:
    """A new game on the real world. The seed only matters for the few random messages."""
    return Game(load_world(WORLD_PATH), rng=random.Random(seed))
