"""Engine core. Importing this package registers the built-in verbs."""

from phork.engine import verbs as _verbs  # noqa: F401
from phork.engine.game import Game

__all__ = ["Game"]
