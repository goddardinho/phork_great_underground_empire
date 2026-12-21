"""Registries for verb handlers, object/room actions and per-turn daemons.

The names are the original MDL names, so a routine in the source maps to one function here:

* `@verb("TAKE")`      verb routines (TAKE, OPENER, ...). Return True when the command "won".
* `@object_action(..)` object actions (<OBJECT ... ACTION-FN>), called with the current verb.
* `@room_action(..)`   room actions (RACTION), called with the verb as the source names it
                       ("LOOK" when the room is described, "GO-IN" after entering, or the
                       verb that just succeeded).
* `@exit_action(..)`   routines of conditional and door exits (CXACTION, DACTION).
* `@vehicle_action(..)` a vehicle's routine, which the source calls with an extra argument:
                       READ-IN before the player's verb runs and READ-OUT after the turn.
                       It is also the vehicle's ordinary object action (no argument).
* `@vehicle_action(..)` a vehicle's routine, which the source calls with an extra argument:
                       READ-IN before the player's verb runs and READ-OUT after the turn
                       (`"IN"` and `"OUT"` here). Without one it is the ordinary object action.
* `@daemon`            functions run after every command. The clock demon is not one of
                       them: `Game.execute` runs it first, and only for a command that parsed.

The player's own action (the dead player's DEAD-FUNCTION) is an object action too; see
`Game.apply_player_action`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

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
# A vehicle's routine: the phase is "IN", "OUT" or None for an ordinary call.
VehicleAction = Callable[["Game", "Command", str | None], bool]

VERBS: dict[str, VerbHandler] = {}
OBJECT_ACTIONS: dict[str, ObjectAction] = {}
ROOM_ACTIONS: dict[str, RoomAction] = {}
EXIT_ACTIONS: dict[str, ExitAction] = {}
VEHICLE_ACTIONS: dict[str, VehicleAction] = {}
DAEMONS: list[Daemon] = []


class MissingAction(NotImplementedError):
    """The source routine for this behaviour has not been ported yet. `output` is what the
    command had printed before it stopped."""

    output: str = ""


def _claim(table: dict[str, Any], name: str, fn: Any) -> None:
    """Register a routine under its source name. A name can only be taken once: a second
    routine would silently replace the first, depending on the order the modules load in."""
    if name in table:
        raise ValueError(f"{name} is registered twice ({table[name].__module__}, {fn.__module__})")
    table[name] = fn


def verb(*names: str) -> Callable[[VerbHandler], VerbHandler]:
    def register(fn: VerbHandler) -> VerbHandler:
        for name in names:
            _claim(VERBS, name, fn)
        return fn

    return register


def object_action(name: str) -> Callable[[ObjectAction], ObjectAction]:
    def register(fn: ObjectAction) -> ObjectAction:
        _claim(OBJECT_ACTIONS, name, fn)
        return fn

    return register


def room_action(name: str) -> Callable[[RoomAction], RoomAction]:
    def register(fn: RoomAction) -> RoomAction:
        _claim(ROOM_ACTIONS, name, fn)
        return fn

    return register


def exit_action(name: str) -> Callable[[ExitAction], ExitAction]:
    def register(fn: ExitAction) -> ExitAction:
        _claim(EXIT_ACTIONS, name, fn)
        return fn

    return register


def vehicle_action(name: str) -> Callable[[VehicleAction], VehicleAction]:
    def register(fn: VehicleAction) -> VehicleAction:
        _claim(VEHICLE_ACTIONS, name, fn)
        _claim(OBJECT_ACTIONS, name, lambda game, cmd: fn(game, cmd, None))
        return fn

    return register


def daemon(fn: Daemon) -> Daemon:
    """Register a function run after every turn."""
    DAEMONS.append(fn)
    return fn
