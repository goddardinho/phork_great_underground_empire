"""Odds and ends of the underground (act3.mud): the Tomb of the Unknown Implementer, the flask,
the old stove, the well, the cakes of the tea room and the brochure from the mailbox. Importing
this module registers them.
"""

from __future__ import annotations

from phork.actions.thief import lift_from_player, lift_from_room
from phork.engine.death import jigs_up
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action
from phork.model import PLAYER, object_holder, room_holder


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


@object_action("COKE-BOTTLES")
def coke_bottles(game: Game, cmd: Command) -> bool:
    """COKE-BOTTLES: breaking them is harmless, and so is whatever you broke them with."""
    if cmd.verb not in ("THROW", "MUNG"):
        return False
    assert cmd.prso is not None
    game.tell(
        "Congratulations!  You've managed to break all those bottles.\n"
        "Fortunately for your feet, they were made of magic glass and disappear\n"
        "immediately."
    )
    if cmd.prsi == "COKES":
        game.remove(cmd.prsi)
        game.tell(f"Somehow, the {game.name(cmd.prso)} managed to disappear as well.")
    game.remove(cmd.prso)
    return True


@object_action("HEAD-FUNCTION")
def head_function(game: Game, cmd: Command) -> bool:
    """HEAD-FUNCTION: tamper with the implementers' heads and you lose your valuables (they go
    into the large case in the living room) and your life."""
    if cmd.verb == "HELLO":
        game.tell("The implementers are dead; therefore they do not respond.")
        return True
    if cmd.verb in ("DESTR", "KICK", "POKE", "ATTAC", "KILL", "RUB", "OPEN", "TAKE", "BURN"):
        game.tell(_string(game, "HEADSTR1"))
        lost = lift_from_player(game)
        lost = lift_from_room(game, game.state.location, 100) + lost
        if lost:
            if game.holder_of("LCASE") is None:
                game.insert("LCASE", room_holder("LROOM"))
            case = object_holder("LCASE")
            game.state.contents[case] = game.contents_of(case) + lost
        # The source says HEADSTR2, which it never defines; HEADSTR is the text it means.
        jigs_up(game, _string(game, "HEADSTR"))
        return True
    return False


def _crypt_state(game: Game) -> str:
    """DPR: the state of the crypt's door."""
    return "open." if game.bit("TOMB", "OPENBIT") else "closed."


@room_action("TOMB-FUNCTION")
def tomb_function(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "TOMB-DESC1") + _crypt_state(game) + _string(game, "TOMB-DESC2"))
        return True
    return False


@room_action("CRYPT-FUNCTION")
def crypt_function(game: Game, verb: str) -> bool:
    if game.flag("END-GAME") and verb == "LOOK":
        game.tell(_string(game, "CRYPT-DESC") + _crypt_state(game))
        return True
    return False


@object_action("CRYPT-OBJECT")
def crypt_object(game: Game, cmd: Command) -> bool:
    """CRYPT-OBJECT: the crypt's door. Before the end game it is the implementers' heads that
    answer to anything done to it. In the end game it opens and closes, and closing it from
    inside starts the three-move wait in the dark that ends in the end game proper."""
    if not game.flag("END-GAME"):
        return head_function(game, cmd)
    if cmd.verb == "OPEN":
        if game.bit("TOMB", "OPENBIT"):
            game.tell("The crypt is already open.")
        else:
            game.set_bit("TOMB", "OPENBIT")
            game.tell("The door of the crypt is extremely heavy, but it opens easily.")
        return True
    if cmd.verb == "CLOSE":
        if game.bit("TOMB", "OPENBIT"):
            game.clear_bit("TOMB", "OPENBIT")
            game.tell("The crypt is closed.")
        else:
            game.tell("The crypt is already closed.")
        if game.state.location == "CRYPT":
            game.clock_int("STRTE", 3)
            return True
    return False


@object_action("FLASK-FUNCTION")
def flask_function(game: Game, cmd: Command) -> bool:
    """FLASK-FUNCTION: opening or breaking the flask releases fatal vapors."""
    if cmd.verb == "OPEN":
        game.mung_room(game.state.location, "Noxious vapors prevent your entry.")
        jigs_up(game, _string(game, "VAPORS"))
        return True
    if cmd.verb in ("MUNG", "THROW"):
        assert cmd.prso is not None
        game.tell("The flask breaks into pieces.")
        game.clear_bit(cmd.prso, "OVISON")
        jigs_up(game, _string(game, "VAPORS"), True)
        return True
    return False


def _rescale(game: Game, here: str, there: str, scale: int, grow: bool) -> None:
    """The tea room's cakes: everything lying in the room moves to the other room, `scale`
    times larger or smaller, and the player goes with it."""
    things = game.contents_of(room_holder(here))
    for thing in things:
        size = game.int_prop(thing, "OSIZE")
        game.state.osize[thing] = size * scale if grow else size // scale
    game.state.contents[room_holder(there)] = things
    game.state.contents[room_holder(here)] = []
    game.goto(there)


@object_action("EATME-FUNCTION")
def eatme_function(game: Game, cmd: Command) -> bool:
    """EATME-FUNCTION: the 'Eat-Me' cake makes the tea room very large. The source puts the
    tea room's objects in the big room in place of its own (the posts are lost)."""
    here = game.state.location
    if cmd.verb != "EAT" or cmd.prso != "ECAKE" or here != "ALICE":
        return False
    game.tell("Suddenly, the room appears to have become very large.")
    game.remove("ECAKE")
    game.clear_bit("ROBOT", "OVISON")
    _rescale(game, here, "ALISM", 64, True)
    return True


def _iceboom(game: Game) -> None:
    game.mung_room(game.state.location, _string(game, "ICEMUNG"))
    jigs_up(game, _string(game, "ICEBLAST"))


@object_action("CAKE-FUNCTION")
def cake_function(game: Game, cmd: Command) -> bool:
    """CAKE-FUNCTION: the iced cakes. Red evaporates, orange explodes and blue shrinks; the
    icing can only be read through the flask."""
    prso, prsi = cmd.prso, cmd.prsi
    here = game.state.location
    if cmd.verb == "READ":
        if prsi is None:
            game.tell(
                "The only writing legible is a capital E.  The rest is too small to\n"
                "be clearly visible."
            )
        elif prsi == "BOTTL":
            game.tell("The letters appear larger, but still are too small to be read.")
        elif prsi == "FLASK":
            word = {"RDICE": "Evaporate", "ORICE": "Explode"}.get(prso or "", "Enlarge")
            game.tell(f"The icing, now visible, says '{word}'.")
        else:
            game.tell("You can't see through that!")
        return True
    if cmd.verb == "EAT" and "ALI" in here:
        assert prso is not None
        if prso == "ORICE":
            game.remove(prso)
            _iceboom(game)
            return True
        if prso == "BLICE":
            game.remove(prso)
            game.tell("The room around you seems to be getting smaller.")
            if here == "ALISM":
                game.set_bit("ROBOT", "OVISON")
                game.clear_bit("POSTS", "OVISON")
                _rescale(game, here, "ALICE", 64, False)
            else:
                jigs_up(game, _string(game, "CRUSHED"))
            return True
        return False
    if cmd.verb == "THROW" and prso == "ORICE" and "ALI" in here:
        game.remove(prso)
        _iceboom(game)
        return True
    if cmd.verb == "THROW" and prso == "RDICE" and prsi == "POOL":
        game.remove("POOL")
        game.tell("The pool of water evaporates, revealing a tin of rare spices.")
        game.set_bit("SAFFR", "OVISON")
        return True
    return False


@object_action("STOVE-FUNCTION")
def stove_function(game: Game, cmd: Command) -> bool:
    """STOVE-FUNCTION: too hot to touch; anything that burns, thrown at it, is burned."""
    if cmd.verb in ("TAKE", "FEEL", "DESTR", "ATTAC"):
        game.tell("The intense heat of the stove keeps you away.")
        return True
    if cmd.verb == "THROW" and cmd.prso is not None and game.bit(cmd.prso, "BURNBIT"):
        return game.perform_verb("BURN", cmd.prso, cmd.prsi)
    return False


@object_action("WELL-FUNCTION")
def well_function(game: Game, cmd: Command) -> bool:
    """WELL-FUNCTION: whatever is thrown, put or dropped into the well lands at the bottom."""
    prso = cmd.prso
    if prso is not None and game.bit(prso, "TAKEBIT") and cmd.verb in ("THROW", "PUT", "DROP"):
        game.tell(f"The {game.name(prso)} is now sitting at the bottom of the well.")
        game.remove(prso)
        game.insert(prso, room_holder("BWELL"))
        return True
    return False


@object_action("BROCHURE")
def brochure(game: Game, cmd: Command) -> bool:
    """BROCHURE: the free brochure (and the stamp on it) and its delivery; also the clock BROIN."""
    if cmd.verb == "C-INT":
        game.tell("There is a knocking sound from the front of the house.")
        game.insert("BROCH", object_holder("MAILB"))
        game.set_flag("BRFLAG2", True)
        return True
    if cmd.prso == "DSTMP":
        if cmd.verb == "TAKE":
            game.clear_bit("BROCH", "CONTBIT")
        return False
    if cmd.verb in ("EXAMI", "LKAT", "READ") and cmd.prso == "BROCH":
        game.tell(_string(game, "BRO1") + game.user + _string(game, "BRO2"))
        if game.holder_of("DSTMP") == object_holder("BROCH"):
            game.tell("Affixed loosely to the brochure is a small stamp.")
            return True
        return False
    # The source tests BR1!-FLAG here, which it never defines; BRFLAG1 is what it means.
    if cmd.verb == "FIND" and game.flag("BRFLAG1"):
        game.tell("It's probably on the way.")
        return True
    if cmd.verb == "SEND":
        if game.flag("BRFLAG2"):
            game.tell("Why? Do you need another one?")
        elif game.flag("BRFLAG1"):
            game.tell("It's probably on the way.")
        else:
            game.set_flag("BRFLAG1", True)
            game.tell("Ok, but you know the postal service...")
        return True
    if cmd.prso == "GBROC":
        game.tell("I don't see any brochure here.")
        return True
    return False


@object_action("CRETIN")
def cretin(game: Game, cmd: Command) -> bool:
    """CRETIN: the player as an object ("give it to me")."""
    if cmd.verb == "GIVE" and cmd.prso is not None and not game.bit(cmd.prso, "NO-CHECK-BIT"):
        game.remove(cmd.prso)
        game.insert(cmd.prso, PLAYER)
        game.tell("Done.")
        return True
    if cmd.verb in ("KILL", "MUNG"):
        jigs_up(game, "If you insist.... Poof, you're dead!")
        return True
    if cmd.verb == "TAKE":
        game.tell("How romantic!")
        return True
    return False
