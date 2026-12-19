"""Lists of objects: "take all", "drop everything", "take the lamp and the sword" and the
verb COUNT (VALUABLES&C and FROB-LOTS in rooms.mud, BUNCHEM in parser.mud, COUNT in act3.mud).
Importing this module registers them.

The parser leaves a list in `Game.bunch`: either a stand-in for "all" (the object EVERY, whose
routine is VALUABLES&C), or the object *BUN* with the verb BUNCH, which BUNCHEM replaces by the
verb that was typed and applies to each object in turn.
"""

from __future__ import annotations

from phork.engine.game import Game
from phork.engine.parser import BUNCH_BITS, BUNCH_OBJECT, Command, Parser, _ParseVector
from phork.engine.registry import MissingAction, object_action, verb
from phork.model import PLAYER, room_holder

LIST_LENGTH = 20  # <IUVECTOR 20>: more objects than this do not fit in a list
EVERY = "EVERY"
POSSESSIONS = "POSSE"


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def valchk(game: Game, mode: str, oid: str, but: list[str]) -> bool:
    """VALCHK: is the object one of "everything", "possessions" or "valuables", and not
    one of the things the player excepted?"""
    wanted = (
        mode == "everything"
        or (mode == "possessions" and oid in game.contents_of(PLAYER))
        or (mode == "valuables" and game.otval(oid) != 0)
    )
    return wanted and oid not in but


def frob_lots(game: Game, cmd: Command, objects: list[str]) -> None:
    """FROB-LOTS: apply the verb to each object, naming it first."""
    verb_id = cmd.verb or ""
    prsi = cmd.prsi
    here = game.state.location
    if verb_id == "TAKE":
        if not game.lit():
            game.tell("It is too dark in here to see.")
            return
        found = False
        for oid in objects:
            if game.bit(oid, "TAKEBIT") or game.bit(oid, "TRYTAKEBIT"):
                game.tell(f"{game.obj(oid).name}:\n  ", end="")
                found = True
                cmd.prso = oid  # the source leaves PRSO at the last object it applied the verb to
                game.perform_verb(verb_id, oid, prsi)
                if game.state.location != here:
                    break
        if not found:
            game.tell("I can't find anything.")
    elif verb_id in ("DROP", "PUT"):
        if verb_id == "PUT" and prsi == cmd.prso:
            game.tell("I should recurse infinitely to teach you a lesson, but...")
            return
        if verb_id == "PUT" and prsi is not None and not game.lit():
            game.tell("It is too dark in here to see.")
            return
        for oid in objects:
            game.tell(f"{game.obj(oid).name}:\n  ", end="")
            cmd.prso = oid
            game.perform_verb(verb_id, oid, prsi)
            if game.state.location != here:
                break


def valuables_and_co(
    game: Game, cmd: Command, mode: str | None = None, allbut: list[str] | None = None
) -> bool:
    """VALUABLES&C: collect the objects "all", "possessions" or "valuables" stand for (except
    those in `allbut`) and apply the verb to them. `mode` is worked out from the command unless
    BUNCHEM, for "all but", says."""
    if mode is None:
        if POSSESSIONS in (cmd.prso, cmd.prsi):
            mode = "possessions"
        elif EVERY in (cmd.prso, cmd.prsi):
            mode = "everything"
        else:
            mode = "valuables"
    but = allbut or []
    state = game.state
    vehicle = state.vehicle
    room_list = (
        game.contents_of(f"O:{vehicle}")
        if vehicle is not None
        else game.contents_of(room_holder(state.location))
    )
    collected: list[str] = []  # in the order the source's list holds them: last found first
    verb_id = cmd.verb
    wrong_verb = False
    if verb_id == "TAKE":
        for oid in room_list:
            if (
                game.bit(oid, "OVISON")
                and not game.bit(oid, "ACTORBIT")
                and valchk(game, mode, oid, but)
            ):
                if len(collected) == LIST_LENGTH:
                    game.tell(_string(game, "LOSSTR"))
                    break
                collected.insert(0, oid)
    elif verb_id == "DROP":
        for oid in game.contents_of(PLAYER):
            if valchk(game, mode, oid, but):
                collected.insert(0, oid)
    elif verb_id == "PUT":
        full = False
        for source in (room_list, game.contents_of(PLAYER)):
            for oid in source:
                if len(collected) == LIST_LENGTH and oid != cmd.prsi:
                    # <RETURN T .RP> only leaves the collecting: what was found is still used
                    game.tell(_string(game, "LOSSTR"))
                    full = True
                    break
                if (source is not room_list or game.bit(oid, "OVISON")) and valchk(
                    game, mode, oid, but
                ):
                    collected.insert(0, oid)
            if full:
                break
    else:
        wrong_verb = True
    if wrong_verb:
        game.tell("I can't do that with everything at once.")
    elif not collected:
        game.tell("I couldn't find any", end="")
        game.tell(" valuables." if mode == "valuables" else "thing.")
    else:
        frob_lots(game, cmd, collected)
    return True


@object_action("VALUABLES&C")
def valuables_and_co_action(game: Game, cmd: Command) -> bool:
    return valuables_and_co(game, cmd)


@verb("BUNCH")
def bunchem(game: Game, cmd: Command) -> bool:
    """BUNCHEM: apply the verb that was typed to each object of "a, b and c" (or to everything
    but what was named, for "all but")."""
    verb_id = game.bunch_verb or ""
    syntax = game.bunch_syn
    cmd.verb = verb_id
    excepting = [bit for bit in BUNCH_BITS.values() if game.bit(BUNCH_OBJECT, bit)]
    if excepting:
        everything = game.bit(BUNCH_OBJECT, BUNCH_BITS[EVERY])
        for bit in BUNCH_BITS.values():
            game.clear_bit(BUNCH_OBJECT, bit)
        mode = "everything" if everything else "valuables"
        return valuables_and_co(game, cmd, mode, list(game.bunch))
    if syntax is None:
        raise MissingAction("BUNCHEM without a syntax")
    here = game.state.location
    parser = Parser(game)
    for oid in game.bunch:
        game.tell(f"{game.obj(oid).name}:")
        pv = _ParseVector(slots=[oid, cmd.prsi])
        if parser.take_it_or_leave_it(syntax, pv):
            game.perform_verb(verb_id, oid, cmd.prsi)
        if game.state.location != here:
            break
    return True


# ---- COUNT ------------------------------------------------------------------------------


def numtell(game: Game, number: int, noun: str) -> None:
    """NUMTELL: "no matches", "1 match", "3 matches" (the verb adds the full stop)."""
    game.tell("no" if number == 0 else str(number), end="")
    game.tell(f" {noun}", end="")
    if number != 1:
        game.tell("s", end="")
    game.tell(".")


@verb("COUNT")
def count(game: Game, cmd: Command) -> bool:
    """COUNT"""
    prso = cmd.prso
    carried = game.contents_of(PLAYER)
    if prso == "BLESS":
        game.tell("Well, for one, you are playing Zork....")
    elif prso == "LEAVE":
        game.tell("There are 69,105 leaves here.")
    elif prso == "BILLS":
        game.tell("Don't you trust me?  There are 200 bills.")
    elif prso == "CANDL":
        game.tell("Let's see, how many objects in a pair?  Don't tell me, I'll get it.")
    else:
        game.tell("You have ", end="")
        if prso == "MATCH":
            matches = game.state.omatch.get("MATCH", 0) - 1
            game.tell(f"{matches}", end="")
            game.tell(" match" + ("." if matches == 1 else "es."))
        elif prso == "VALUA":
            numtell(game, sum(1 for o in carried if game.otval(o) != 0), "valuable")
            if game.state.location == "LROOM":
                game.tell("Your adventure has netted ", end="")
                numtell(game, len(game.contents_of("O:TCASE")), "treasure")
            else:
                return False  # the closing AND of the clause is false away from the living room
        elif prso == "POSSE":
            numtell(game, len(carried), "possession")
        else:
            game.tell("lost your mind.")
    return True
