"""Light sources that burn down (act1.mud, "LET THERE BE LIGHT SOURCES").

A lamp's OLINT property holds a counter and its clock event. Turning the lamp on enables the
event; when the event fires LIGHT-INT announces how dim it has become and schedules the next
stage, until the last stage puts the light out for good.
"""

from __future__ import annotations

from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action
from phork.model import Orphan, room_holder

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


def lit_flags(game: Game, object_id: str, on: bool) -> None:
    for flag in ("FLAMEBIT", "LIGHTBIT", "ONBIT"):
        if on:
            game.set_bit(object_id, flag)
        else:
            game.clear_bit(object_id, flag)


@object_action("MATCH-FUNCTION")
def match_function(game: Game, cmd: Command) -> bool:
    """MATCH-FUNCTION: a match burns for two turns."""
    if cmd.verb == "LIGHT" and cmd.prso == "MATCH":
        left = game.state.omatch["MATCH"] - 1
        game.state.omatch["MATCH"] = left
        if left < 0:
            game.tell("I'm afraid that you have run out of matches.")
        else:
            lit_flags(game, "MATCH", True)
            game.clock_int("MATIN", 2)
            game.tell("One of the matches starts to burn.")
        return True
    if cmd.verb == "TRNOF" and game.bit("MATCH", "LIGHTBIT"):
        game.tell("The match is out.")
        lit_flags(game, "MATCH", False)
        game.clock_int("MATIN", 0)
        return True
    if cmd.verb == "C-INT":
        game.tell("The match has gone out.")
        lit_flags(game, "MATCH", False)
        return True
    return False


CANDLE_TICKS = (20, 10, 5, 0)  # <PSETG CANDLE-TICKS [20 10 5 0]>
CDIMMER = "The candles grow shorter."
CANDLE_TELLS = (CDIMMER, CDIMMER, "The candles are very short.")


@object_action("CANDLES")
def candles(game: Game, cmd: Command) -> bool:
    """CANDLES: they burn for 50 turns once lit; matches, the torch and the cave's wind all act
    on them."""
    if cmd.prsi == "CANDL":
        return False
    if cmd.verb == "TAKE" and game.bit("CANDL", "ONBIT"):
        game.clock_enable("CNDIN")
        return False
    if cmd.verb in ("TRNON", "BURN", "LIGHT"):
        if not game.bit("CANDL", "LIGHTBIT"):
            game.tell("Alas, there's not much left of the candles.  Certainly not enough to\nburn.")
        elif cmd.prsi is None:
            game.tell("With what?")
            game.state.orphan = Orphan(True, "LIGHT", "CANDL", "WITH")
            game.parse_won = False
        elif cmd.prsi == "MATCH" and game.bit("MATCH", "ONBIT"):
            if game.bit("CANDL", "ONBIT"):
                game.tell("The candles are already lighted.")
            else:
                game.set_bit("CANDL", "ONBIT")
                game.tell("The candles are lighted.")
                game.clock_enable("CNDIN")
        elif cmd.prsi == "TORCH":
            if game.bit("CANDL", "ONBIT"):
                game.tell("You realize, just in time, that the candles are already lighted.")
            else:
                game.tell("The heat from the torch is so intense that the candles are vaporised.")
                game.remove("CANDL")
        else:
            game.tell("You have to light them with something that's burning, you know.")
        return True
    if cmd.verb == "TRNOF":
        game.clock_disable("CNDIN")
        if game.bit("CANDL", "ONBIT"):
            game.tell("The flame is extinguished.")
            game.clear_bit("CANDL", "ONBIT")
        else:
            game.tell("The candles are not lighted.")
        return True
    if cmd.verb == "C-INT":
        light_int(game, "CANDL", "CNDIN", CANDLE_TICKS, CANDLE_TELLS)
        return True
    return False
