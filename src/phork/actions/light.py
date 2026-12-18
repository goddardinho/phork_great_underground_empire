"""Light sources that burn down (act1.mud, "LET THERE BE LIGHT SOURCES").

A lamp's OLINT property holds a counter and its clock event. Turning the lamp on enables the
event; when the event fires LIGHT-INT announces how dim it has become and schedules the next
stage, until the last stage puts the light out for good.
"""

from __future__ import annotations

from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action
from phork.model import room_holder

LAMP_TICKS = (50, 30, 20, 10, 4, 0)  # <PSETG LAMP-TICKS [50 30 20 10 4 0]>
DIMMER = "The lamp appears to be getting dimmer."
LAMP_TELLS = (DIMMER, DIMMER, DIMMER, DIMMER, "The lamp is dying.")


def light_int(
    game: Game, object_id: str, event: str, ticks: tuple[int, ...], tells: tuple[str, ...]
) -> None:
    """LIGHT-INT: advance the object's burn stage and set the clock for the next one."""
    count = game.state.light_counts[object_id] + 1
    game.state.light_counts[object_id] = count
    game.clock_int(event, ticks[count - 1])
    # OROOM is false for anything carried or inside a container; those messages are always shown.
    holder = game.holder_of(object_id)
    near = (
        holder is None or not holder.startswith("R:") or holder == room_holder(game.state.location)
    )
    if ticks[count - 1] == 0:
        if near:
            game.tell(f"I hope you have more light than from a {game.obj(object_id).name}.")
        game.clear_bit(object_id, "LIGHTBIT")
        game.clear_bit(object_id, "ONBIT")
    elif near:
        game.tell(tells[count - 1])


@object_action("LANTERN")
def lantern(game: Game, cmd: Command) -> bool:
    """LANTERN: only turning it on or off leaves the verb to the general routine (False)."""
    if cmd.verb == "THROW":
        game.tell("The lamp has smashed into the floor and the light has gone out.")
        game.clock_disable("LNTIN")
        game.remove("LAMP")
        game.insert("BLAMP", room_holder(game.state.location))
        return True
    if cmd.verb == "C-INT":
        light_int(game, "LAMP", "LNTIN", LAMP_TICKS, LAMP_TELLS)
        return True
    if cmd.verb in ("TRNON", "LIGHT"):
        game.clock_enable("LNTIN")
    elif cmd.verb == "TRNOF":
        game.clock_disable("LNTIN")
    return False
