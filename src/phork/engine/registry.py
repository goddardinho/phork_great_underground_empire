"""Registries for verb handlers and per-turn daemons."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from phork.engine.game import Game
    from phork.engine.parser import Command

VerbHandler = Callable[["Game", "Command"], str]
Daemon = Callable[["Game"], str | None]

VERBS: dict[str, VerbHandler] = {}
DAEMONS: list[Daemon] = []


def verb(name: str) -> Callable[[VerbHandler], VerbHandler]:
    def register(fn: VerbHandler) -> VerbHandler:
        VERBS[name] = fn
        return fn

    return register


def daemon(fn: Daemon) -> Daemon:
    """Register a function run after every turn; a returned string is appended to the output."""
    DAEMONS.append(fn)
    return fn
