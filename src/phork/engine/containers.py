"""Verbs for containers, liquids, locks and things that burn or turn (act1.mud, act2.mud,
rooms.mud): looking inside and under, finding, filling, eating and drinking, locking and
unlocking, turning, pumping, digging, brushing, oiling, pouring on. Importing this module
registers them.
"""

from __future__ import annotations

from phork.engine.describe import print_cont
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import MissingAction, verb
from phork.model import PLAYER, Orphan, room_holder

OPENABLE = ("DOORBIT", "CONTBIT")


def _name(game: Game, object_id: str) -> str:
    return game.obj(object_id).name


def _object(cmd: Command) -> str:
    if cmd.prso is None:
        raise MissingAction(f"{cmd.verb} without an object")
    return cmd.prso


def openable(game: Game, object_id: str) -> bool:
    return any(game.bit(object_id, flag) for flag in OPENABLE)


# ---- looking ----------------------------------------------------------------------------


@verb("LKIN")
def look_inside(game: Game, cmd: Command) -> bool:
    """LOOK-INSIDE"""
    prso = _object(cmd)
    name = _name(game, prso)
    if game.object_action(cmd):
        return True
    if game.bit(prso, "DOORBIT"):
        if game.bit(prso, "OPENBIT"):
            game.tell(f"The {name} is open, but I can't tell what's beyond it.")
        else:
            game.tell(f"The {name} is closed.")
    elif game.bit(prso, "CONTBIT"):
        if game.see_inside(prso):
            if game.contents_of(f"O:{prso}"):
                print_cont(game, prso, "")
            else:
                game.tell(f"The {name} is empty.")
        else:
            game.tell(f"The {name} is closed.")
    else:
        game.tell(f"I don't know how to look inside a {name}.")
    return True


@verb("LKUND")
def look_under(game: Game, cmd: Command) -> bool:
    """LOOK-UNDER"""
    if not game.object_action(cmd):
        game.tell("There is nothing interesting there.")
    return True


def find_frob(
    game: Game, cmd: Command, objects: list[str], in_what: str, start: str, end: str
) -> None:
    """FIND-FROB: say where the object is, if it is in the list or in an open or transparent
    container in the list."""
    target = _object(cmd)
    for oid in objects:
        if oid == target:
            game.tell(f"{start}{_name(game, oid)}{end}")
        elif game.bit(oid, "TRANSBIT") or (openable(game, oid) and game.bit(oid, "OPENBIT")):
            for inner in game.contents_of(f"O:{oid}"):
                if inner == target:
                    game.tell(f"{start}{_name(game, inner)}{end}")
                    game.tell(f"It is in the {_name(game, oid)}{in_what}")


@verb("FIND")
def find(game: Game, cmd: Command) -> bool:
    """FIND"""
    if game.object_action(cmd):
        return True
    if cmd.prso is not None:
        here = room_holder(game.state.location)
        find_frob(
            game, cmd, game.contents_of(here), ", which is in the room.", "There is a ", " here."
        )
        find_frob(
            game,
            cmd,
            game.contents_of(PLAYER),
            ", which you are carrying.",
            "You are carrying a ",
            ".",
        )
    return True


# ---- filling, eating and drinking -------------------------------------------------------


@verb("FILL")
def fill(game: Game, cmd: Command) -> bool:
    """FILL: with water where there is some, else it asks with what."""
    prso = _object(cmd)
    if cmd.prsi is None:
        if "RGWATER" in game.room.global_bits:
            cmd.prsi = "GWATE"
        else:
            game.tell("With what?")
            game.state.orphan = Orphan(True, "FILL", prso, "WITH")
            game.parse_won = False
            return False
    if game.object_action(cmd):
        return True
    if cmd.prsi != "WATER":
        return game.perform_verb("PUT", cmd.prsi, prso)
    return False  # filling from water with no routine of its own says nothing


@verb("EAT", "DRINK")
def eat(game: Game, cmd: Command) -> bool:
    """EAT: also the routine behind drink."""
    prso = _object(cmd)
    carried = game.contents_of(PLAYER)
    holder = game.holder_of(prso)
    container = holder[2:] if holder is not None and holder.startswith("O:") else None
    food = game.bit(prso, "FOODBIT")
    drink = game.bit(prso, "DRINKBIT")
    if game.object_action(cmd):
        return True
    if food and prso in carried:
        if cmd.verb == "DRINK":
            game.tell("How can I drink that?")
        else:
            game.tell("Thank you very much.  It really hit the spot.")
            game.remove(prso)
    elif drink:
        if game.obj(prso).scope == "global" or (
            container is not None and container in carried and game.bit(container, "OPENBIT")
        ):
            game.tell(
                "Thank you very much.  I was rather thirsty (from all this talking,\nprobably)."
            )
            if container is not None:
                game.remove(prso)
            else:
                return False  # drinking from a global (a stream): the COND has no value
        else:
            game.tell("I'd like to, but I can't get to it.")
    elif not (food or drink):
        game.tell(f"I don't think that the {_name(game, prso)} would agree with you.")
    else:
        game.tell("I think you should get that first.")
    return True


# ---- locks ------------------------------------------------------------------------------


def dput(game: Game, door: str, text: str) -> None:
    """DPUT: change what the door says when someone tries to go through it closed."""
    here = game.state.location
    for exit_ in game.room.exits.values():
        if exit_.kind == "door" and exit_.door == door and exit_.to is not None:
            game.state.door_strings[game.door_key(door, here, exit_.to)] = text
            return


@verb("LOCK")
def locker(game: Game, cmd: Command) -> bool:
    """LOCKER: only the grating can be locked."""
    if game.object_action(cmd):
        return True
    if cmd.prso == "GRATE" and game.state.location == "MGRAT":
        game.set_flag("GRUNLOCK", False)
        game.tell("The grate is locked.")
        dput(game, "GRATE", "The grate is locked.")
    else:
        game.tell("It doesn't seem to work.")
    return True


@verb("UNLOC")
def unlocker(game: Game, cmd: Command) -> bool:
    """UNLOCKER"""
    if game.object_action(cmd):
        return True
    if cmd.prso == "GRATE" and game.state.location == "MGRAT":
        if cmd.prsi == "KEYS":
            game.set_flag("GRUNLOCK", True)
            game.tell("The grate is unlocked.")
            dput(game, "GRATE", "The grate is closed.")
        else:
            game.tell(f"Can you unlock a grating with a {_name(game, _indirect(cmd))}?")
    else:
        game.tell("It doesn't seem to work.")
    return True


def _indirect(cmd: Command) -> str:
    if cmd.prsi is None:
        raise MissingAction(f"{cmd.verb} without an indirect object")
    return cmd.prsi


# ---- turning, pumping, digging ----------------------------------------------------------


@verb("TURN")
def turner(game: Game, cmd: Command) -> bool:
    """TURNER"""
    prso = _object(cmd)
    if not game.bit(prso, "TURNBIT"):
        game.tell("You can't turn that!")
        return True
    prsi = _indirect(cmd)
    if game.bit(prsi, "TOOLBIT"):
        return game.object_action(cmd)
    game.tell(f"You certainly can't turn it with a {_name(game, prsi)}.")
    return True


@verb("TRNTO", "SPIN")
def turn_to(game: Game, cmd: Command) -> bool:
    """TURNTO"""
    if not game.object_action(cmd):
        game.tell("That cannot be turned.")
    return True


@verb("INFLA")
def inflater(game: Game, cmd: Command) -> bool:
    """INFLATER"""
    if not game.object_action(cmd):
        game.tell("How can you inflate that?")
    return True


@verb("DEFLA")
def deflater(game: Game, cmd: Command) -> bool:
    """DEFLATER"""
    if not game.object_action(cmd):
        game.tell("Come on, now!")
    return True


@verb("PMPUP")
def pumper(game: Game, cmd: Command) -> bool:
    """PUMPER: pumping up means inflating with the pump, which has to be at hand."""
    if game.in_room("PUMP") or "PUMP" in game.contents_of(PLAYER):
        cmd.prsi, cmd.verb = "PUMP", "INFLA"
        return inflater(game, cmd)
    game.tell("I really don't see how.")
    return True


@verb("DIG")
def digger(game: Game, cmd: Command) -> bool:
    """DIGGER"""
    prsi = _indirect(cmd)
    if prsi == "SHOVE":
        return game.object_action(cmd)
    if game.bit(prsi, "TOOLBIT"):
        game.tell(f"Digging with the {_name(game, prsi)} is slow and tedious.")
    else:
        game.tell(f"Digging with a {_name(game, prsi)} is silly.")
    return True


# ---- brushing, oiling, pouring ----------------------------------------------------------


@verb("BRUSH")
def brush(game: Game, cmd: Command) -> bool:
    """BRUSH"""
    from phork.engine.death import jigs_up

    if cmd.prso != "TEETH":
        game.tell("If you wish, but I can't understand why??")
    elif cmd.prsi == "PUTTY" and "PUTTY" in game.contents_of(PLAYER):
        return jigs_up(
            game,
            "Well, you seem to have been brushing your teeth with some sort of\n"
            "glue. As a result, your mouth gets glued together (with your nose)\n"
            "and you die of respiratory failure.",
        )
    elif cmd.prsi is None:
        game.tell(
            "Dental hygiene is highly recommended, but I'm not sure what you want\n"
            "to brush them with."
        )
    else:
        game.tell(f"A nice idea, but with a {_name(game, cmd.prsi)}?")
    return True


@verb("OIL")
def oil(game: Game, cmd: Command) -> bool:
    """OIL"""
    if cmd.prsi == "PUTTY":
        if not game.object_action(cmd):
            game.tell("That's not very useful.")
    else:
        game.tell("You probably put spinach in your gas tank, too.")
    return True


@verb("PORON")
def pour_on(game: Game, cmd: Command) -> bool:
    """POUR-ON: only water can be poured, and it puts nothing out but the torch's fire."""
    if cmd.prso != "WATER":
        game.tell("You can't pour that on anything.")
        return True
    prsi = _indirect(cmd)
    if game.object_action(cmd):
        pass
    elif game.holder_of(prsi) == "O:RECEP":
        game.tell(f"The water enters but cannot stop the {_name(game, prsi)}from burning.")
    elif all(game.bit(prsi, flag) for flag in ("FLAMEBIT", "LIGHTBIT", "ONBIT")):
        game.remove("WATER")
        if prsi == "TORCH":
            game.tell("The water evaporates before it gets close.")
        else:
            game.tell(f"The {_name(game, prsi)} is extinguished.")
    else:
        game.tell(
            f"The water spills over the {_name(game, prsi)} and to the floor where it evaporates."
        )
        game.remove("WATER")
    return True
