"""Registries for verb handlers, object/room actions and per-turn daemons.

The names are the original MDL names, so a routine in the source maps to one function here:

* `@verb("TAKE")`      verb routines (TAKE, OPENER, ...). Return True when the command "won".
* `@object_action(..)` object actions (<OBJECT ... ACTION-FN>), called with the current verb.
* `@room_action(..)`   room actions (RACTION), called with the verb as the source names it
                       ("LOOK" when the room is described, "GO-IN" after entering, or the
                       verb that just succeeded).
* `@exit_action(..)`   routines of conditional and door exits (CXACTION, DACTION).
* `@daemon`            functions run after every command. The clock demon is not one of
                       them: `Game.execute` runs it first, and only for a command that parsed.

The player's own action (the dead player's DEAD-FUNCTION) is an object action too; see
`Game.apply_player_action`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from phork.engine.game import Game
    from phork.engine.parser import Command

VerbHandler = Callable[["Game", "Command"], bool]
ObjectAction = Callable[["Game", "Command"], bool]
RoomAction = Callable[["Game", str], bool]
Daemon = Callable[["Game"], object]
# An exit's own routine (CXACTION, DACTION): a room id to go to, True when it dealt with the
# move itself, False to let the exit's flag or door decide.
ExitAction = Callable[["Game"], str | bool]

VERBS: dict[str, VerbHandler] = {}
OBJECT_ACTIONS: dict[str, ObjectAction] = {}
ROOM_ACTIONS: dict[str, RoomAction] = {}
EXIT_ACTIONS: dict[str, ExitAction] = {}
DAEMONS: list[Daemon] = []


class MissingAction(NotImplementedError):
    """The source routine for this behaviour has not been ported yet. `output` is what the
    command had printed before it stopped."""

    output: str = ""


def verb(*names: str) -> Callable[[VerbHandler], VerbHandler]:
    def register(fn: VerbHandler) -> VerbHandler:
        for name in names:
            VERBS[name] = fn
        return fn

    return register


def object_action(name: str) -> Callable[[ObjectAction], ObjectAction]:
    def register(fn: ObjectAction) -> ObjectAction:
        OBJECT_ACTIONS[name] = fn
        return fn

    return register


def room_action(name: str) -> Callable[[RoomAction], RoomAction]:
    def register(fn: RoomAction) -> RoomAction:
        ROOM_ACTIONS[name] = fn
        return fn

    return register


def exit_action(name: str) -> Callable[[ExitAction], ExitAction]:
    def register(fn: ExitAction) -> ExitAction:
        EXIT_ACTIONS[name] = fn
        return fn

    return register


def daemon(fn: Daemon) -> Daemon:
    """Register a function run after every turn."""
    DAEMONS.append(fn)
    return fn
