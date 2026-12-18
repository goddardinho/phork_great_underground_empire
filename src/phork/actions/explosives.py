"""The brick and its fuse, the safe, the coal gas and the bat (act2.mud): what blows up and
what it wrecks. Importing this module registers them.

`Game.mung_room` wrecks a room (RMUNGBIT and a new description): entering it only shows that
description. The fuse is a clock event; when it fires where the brick is, the brick explodes.
"""

from __future__ import annotations

from phork.engine.death import jigs_up
from phork.engine.describe import room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action
from phork.model import PLAYER, object_holder, room_holder

DEBRIS = "The way is blocked by debris from an explosion."


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


@object_action("BRICK-FUNCTION")
def brick_function(game: Game, cmd: Command) -> bool:
    """BRICK-FUNCTION: burning the brick is a bad idea."""
    if cmd.verb == "BURN":
        game.remove("BRICK")
        return jigs_up(game, _string(game, "BRICK-BOOM"))
    return False


@object_action("FUSE-FUNCTION")
def fuse_function(game: Game, cmd: Command) -> bool:
    """FUSE-FUNCTION: lit, the wire burns for two turns and then the brick goes off."""
    state = game.state
    if cmd.verb == "BURN":
        game.tell("The wire starts to burn.")
        game.clock_int("FUSIN", 2, enable=True)
        return True
    if cmd.verb == "C-INT":
        here = state.location
        if game.holder_of("FUSE") == object_holder("BRICK"):
            brick_room = game.room_of("BRICK") or here
            if brick_room == here:
                game.mung_room(brick_room, DEBRIS)
                jigs_up(game, _string(game, "BRICK-BOOM"))
            elif brick_room == "SAFE":
                game.clock_int("SAFIN", 5)
                state.munged_room = brick_room
                game.tell("There is an explosion nearby.")
                if "BRICK" in game.contents_of(object_holder("SSLOT")):
                    game.clear_bit("SSLOT", "OVISON")
                    game.set_bit("SAFE", "OPENBIT")
                    game.set_flag("SAFE-FLAG", True)
            else:
                game.tell("There is an explosion nearby.")
                game.clock_int("SAFIN", 5)
                state.munged_room = brick_room
                for item in game.contents_of(room_holder(brick_room)):
                    if game.bit(item, "TAKEBIT"):
                        game.clear_bit(item, "OVISON")
                if brick_room == "LROOM":
                    # what was in the trophy case is gone with it
                    state.contents["O:TCASE"] = []
            game.remove("BRICK")
        elif game.room_of("FUSE") in (None, here):
            game.tell("The wire rapidly burns into nothingness.")
        game.remove("FUSE")
        return True
    return False


@object_action("SAFE-MUNG")
def safe_mung(game: Game, cmd: Command) -> bool:
    """SAFE-MUNG: some turns after an explosion a room collapses."""
    state = game.state
    room = state.munged_room
    if state.location == room:
        if game.room_bit(room, "RHOUSEBIT"):
            text = (
                "The house shakes, and the ceiling of the room you're in collapses,\n"
                "turning you into a pancake."
            )
        else:
            text = (
                "The room trembles and 50,000 pounds of rock fall on you, turning you\n"
                "into a pancake."
            )
        jigs_up(game, text)
    else:
        game.tell(
            "You may recall that recent explosion.  Well, probably as a result of\n"
            "that, you hear an ominous rumbling, as if one of the rooms in the\n"
            "dungeon had collapsed."
        )
        if room == "SAFE":
            game.clock_int("LEDIN", 8)
    game.mung_room(room, DEBRIS)
    return True


@object_action("LEDGE-MUNG")
def ledge_mung(game: Game, cmd: Command) -> bool:
    """LEDGE-MUNG: the wide ledge collapses after the safe room's explosion."""
    state = game.state
    room = "LEDG4"
    if state.location == room:
        if state.vehicle is not None:
            if state.btie is not None:
                room = "VLBOT"
                state.bloc = room
                game.remove("BALLO")
                game.insert("DBALL", room_holder(room))
                state.btie = None
                state.binf = None
                game.clock_disable("BINT")
                game.clock_disable("BRNIN")
                jigs_up(
                    game,
                    "The ledge collapses, probably as a result of the explosion.  A large\n"
                    "chunk of it, which is attached to the hook, drags you down to the\n"
                    "ground.  Fatally.",
                )
            else:
                game.tell("The ledge collapses, leaving you with no place to land.")
        else:
            jigs_up(
                game,
                "The force of the explosion has caused the ledge to collapse\nbelatedly.",
            )
    else:
        game.tell("The ledge collapses, giving you a narrow escape.")
    game.mung_room(room, "The ledge has collapsed and cannot be landed on.")
    return True


@room_action("SAFE-ROOM")
def safe_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        text = (
            "You are in a dusty old room which is virtually featureless, except\n"
            "for an exit on the north side."
        )
        if game.flag("SAFE-FLAG"):
            text += "\nOn the far wall is a rusty box, whose door has been blown off."
        else:
            text += (
                "\nImbedded in the far wall, there is a rusty old box.  It appears that\n"
                "the box is somewhat damaged, since an oblong hole has been chipped\n"
                "out of the front of it."
            )
        game.tell(text)
        return True
    return False


@object_action("SAFE-FUNCTION")
def safe_function(game: Game, cmd: Command) -> bool:
    if cmd.verb == "TAKE":
        game.tell("The box is imbedded in the wall.")
    elif cmd.verb == "OPEN":
        if game.flag("SAFE-FLAG"):
            game.tell("The box has no door!")
        else:
            game.tell("The box is rusted and will not open.")
    elif cmd.verb == "CLOSE":
        if game.flag("SAFE-FLAG"):
            game.tell("The box has no door!")
        else:
            game.tell("The box is not open, chomper!")
    else:
        return False
    return True


@room_action("BOOM-ROOM")
def boom_room(game: Game, verb: str) -> bool:
    """BOOM-ROOM: the coal gas goes off if you bring a flame into the room, or light one in it."""
    dummy = verb in ("ON", "TRNON", "LIGHT", "BURN")
    if verb != "GO-IN" and not dummy:
        return False
    carried = game.contents_of(PLAYER)
    for flame in ("CANDL", "TORCH", "MATCH"):
        if flame in carried and game.bit(flame, "ONBIT"):
            name = game.obj(flame).name
            if dummy:
                game.tell(
                    "I didn't realize that adventurers are stupid enough to light a \n"
                    f"{name} in a room which reeks of coal gas.\n"
                    "Fortunately, there is justice in the world."
                )
            else:
                game.tell(
                    "Oh dear.  It appears that the smell coming from this room was coal\n"
                    f"gas.  I would have thought twice about carrying a {name}in here."
                )
            return jigs_up(game, "   BOOOOOOOOOOOM      ")
    return False


def fly_me(game: Game) -> bool:
    """FLY-ME: the bat carries you off to somewhere in the mine."""
    game.tell(
        "A deranged giant vampire bat (a reject from WUMPUS) swoops down\n"
        "from his belfry and lifts you away...."
    )
    drops = game.world.strings["BAT-DROPS"]
    game.goto(game.pick_one("BAT-DROPS") if isinstance(drops, list) else drops)
    room_info(game)
    return True


@object_action("FLY-ME")
def bat_object(game: Game, cmd: Command) -> bool:
    return fly_me(game)


@room_action("BATS-ROOM")
def bats_room(game: Game, verb: str) -> bool:
    garlic = "GARLI" in game.contents_of(PLAYER)
    if verb == "GO-IN" and not garlic:
        return fly_me(game)
    if verb == "LOOK":
        game.tell("You are in a small room which has only one door, to the east.")
        if garlic:
            game.tell(
                "In the corner of the room on the ceiling is a large vampire bat who\n"
                "is obviously deranged and holding his nose."
            )
        return True
    return False
