from __future__ import annotations

import os
import random
from pathlib import Path

import pytest

from phork.engine import Game
from phork.model import load_world

WORLD_PATH = Path(__file__).parent.parent / "src" / "phork" / "data" / "world.json"
MDL_DIR = Path(__file__).parent.parent / "zork_mtl_source"

# The MDL source is a git submodule. Locally a missing checkout skips the tests that need it;
# in CI (where CI is set) it must be present, so a broken checkout fails instead of skipping.
needs_source = pytest.mark.skipif(
    not (MDL_DIR / "dung.mud").exists() and not os.environ.get("CI"),
    reason="zork_mtl_source not checked out (git submodule update --init)",
)


def make_game(seed: int = 0) -> Game:
    """A new game on the real world. The seed only matters for the few random messages."""
    return Game(load_world(WORLD_PATH), rng=random.Random(seed))


class FixedRandom(random.Random):
    """A generator whose every roll is `value`, to force a PROB one way or the other."""

    def __init__(self, value: int) -> None:
        super().__init__()
        self.value = value

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        return self.value


class ScriptedRandom(random.Random):
    """A generator that returns the given rolls in order, to decide a fight blow by blow. Each
    roll must fit the range asked for, so a test cannot silently ask for something else."""

    def __init__(self, rolls: list[int]) -> None:
        super().__init__()
        self.rolls = list(rolls)

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        bound = start if stop is None else stop
        roll = self.rolls.pop(0)
        assert 0 <= roll < bound, f"roll {roll} does not fit randrange({bound})"
        return roll
