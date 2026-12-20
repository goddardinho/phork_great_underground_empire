"""Flood Control Dam #3, the maintenance room, the reservoir, the falls and the river's banks
(act1.mud, act2.mud, act3.mud). Importing this module registers them.

The dam's gates (`GATE-FLAG`, the yellow and brown buttons) let the bolt open and close the
sluices, which empties or fills the reservoir (`LOW-TIDE`, the room bits of `RESER`). The blue
button springs a leak in the maintenance room: `State.counters["WATER-LEVEL"]` rises every turn
(the clock event `MNTIN`) until the room is full, unless the leak is plugged.
"""

from __future__ import annotations

from phork.engine.death import jigs_up
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action
from phork.model import PLAYER, object_holder, room_holder


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def _name(game: Game, object_id: str) -> str:
    return game.obj(object_id).name


def water_level(game: Game) -> int:
    return game.state.counters.get("WATER-LEVEL", 0)


@room_action("DAM-ROOM")
def dam_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "DAM-DESC"))
        game.tell(_string(game, "LTIDE-DESC" if game.flag("LOW-TIDE") else "HTIDE-DESC"))
        game.tell(
            "There is a control panel here.  There is a large metal bolt on the \n"
            "panel. Above the bolt is a small green plastic bubble."
        )
        if game.flag("GATE-FLAG"):
            game.tell("The green bubble is glowing.")
        return True
    return False


@object_action("BOLT-FUNCTION")
def bolt_function(game: Game, cmd: Command) -> bool:
    """BOLT-FUNCTION: with the wrench, and once the gates are enabled, the bolt opens and closes
    the sluices."""
    if cmd.verb == "TURN":
        if cmd.prsi == "WRENC":
            if not game.flag("GATE-FLAG"):
                game.tell("The bolt won't turn with your best effort.")
            elif game.flag("LOW-TIDE"):
                game.set_flag("LOW-TIDE", False)
                game.tell("The sluice gates close and water starts to collect behind the dam.")
                game.set_room_bit("RESER", "RWATERBIT")
                game.clear_room_bit("RESER", "RLANDBIT")
                if "TRUNK" in game.contents_of(room_holder("RESER")):
                    game.clear_bit("TRUNK", "OVISON")
            else:
                game.set_flag("LOW-TIDE", True)
                game.tell("The sluice gates open and water pours through the dam.")
                game.clear_bit("COFFI", "SACREDBIT")
                game.set_room_bit("RESER", "RLANDBIT")
                game.clear_room_bit("RESER", "RWATERBIT")
                game.state.seen_rooms.discard("RESER")
                game.set_bit("TRUNK", "OVISON")
        else:
            assert cmd.prsi is not None
            game.tell(f"The bolt won't turn using the {_name(game, cmd.prsi)}.")
        return True
    if cmd.verb == "OIL":
        game.tell(
            "Hmm.  It appears the tube contained glue, not oil.  Turning the bolt\n"
            "won't get any easier...."
        )
        return True
    return False


@object_action("DBUTTONS")
def dam_buttons(game: Game, cmd: Command) -> bool:
    """DBUTTONS: the four buttons of the maintenance room."""
    if cmd.verb != "PUSH":
        return False
    state = game.state
    here = state.location
    if cmd.prso == "BLBUT":
        if water_level(game) == 0:
            game.set_bit("LEAK", "OVISON")
            state.room_gbits.setdefault(here, set()).add("RGWATER")
            game.tell(
                "There is a rumbling sound and a stream of water appears to burst\n"
                "from the east wall of the room (apparently, a leak has occurred in a\n"
                "pipe.)"
            )
            state.counters["WATER-LEVEL"] = 1
            game.clock_int("MNTIN", -1)
        else:
            game.tell("The blue button appears to be jammed.")
        return True
    if cmd.prso == "RBUTT":
        if game.room_bit(here, "RLIGHTBIT"):
            game.clear_room_bit(here, "RLIGHTBIT")
            game.tell("The lights within the room shut off.")
        else:
            game.set_room_bit(here, "RLIGHTBIT")
            game.tell("The lights within the room come on.")
        return True
    if cmd.prso == "BRBUT":
        game.set_flag("GATE-FLAG", False)
        game.tell("Click.")
        return True
    if cmd.prso == "YBUTT":
        game.set_flag("GATE-FLAG", True)
        game.tell("Click.")
        return True
    return False


@object_action("TOOL-CHEST")
def tool_chest(game: Game, cmd: Command) -> bool:
    if cmd.verb == "EXAMI":
        game.tell("The chests are all empty.")
    elif cmd.verb == "TAKE":
        game.tell("The chests are fastened to the walls.")
    else:
        return False
    return True


@room_action("MAINT-ROOM")
def maint_room(game: Game, verb: str) -> bool:
    """MAINT-ROOM: the water rises each turn the clock fires."""
    if verb != "C-INT":
        return False
    state = game.state
    level = water_level(game) + 1
    state.counters["WATER-LEVEL"] = level
    here = state.location == "MAINT"
    if here:
        depths = game.world.strings["DROWNINGS"]
        game.tell(f"The water level here is now {depths[level // 2]}")
    if level >= 16:
        game.mung_room("MAINT", "The room is full of water and cannot be entered.")
        game.clock_int("MNTIN", 0)
        if here:
            jigs_up(game, "I'm afraid you have done drowned yourself.")
    return True


@object_action("LEAK-FUNCTION")
def leak_function(game: Game, cmd: Command) -> bool:
    """LEAK-FUNCTION: only the viscous material stops the leak."""
    if cmd.prso == "LEAK" and cmd.verb == "PLUG" and water_level(game) > 0:
        if cmd.prsi == "PUTTY":
            game.state.counters["WATER-LEVEL"] = -1
            game.clock_int("MNTIN", 0)
            game.tell(
                "By some miracle of elven technology, you have managed to stop the\n"
                "leak in the dam."
            )
        else:
            assert cmd.prsi is not None
            game.tell(f"With a {_name(game, cmd.prsi)}?")
        return True
    return False


@object_action("PLEAK")
def pleak(game: Game, cmd: Command) -> bool:
    if cmd.verb == "TAKE":
        game.tell(game.pick_one("YUKS"))
    elif cmd.verb == "PLUG":
        game.tell("The leak is too high above you to reach.")
    else:
        return False
    return True


@object_action("TUBE-FUNCTION")
def tube_function(game: Game, cmd: Command) -> bool:
    if cmd.verb == "PUT" and cmd.prsi == "TUBE":
        game.tell("The tube refuses to accept anything.")
        return True
    if cmd.verb == "SQUEE":
        assert cmd.prso is not None
        if game.bit(cmd.prso, "OPENBIT") and game.holder_of("PUTTY") == object_holder(cmd.prso):
            game.remove("PUTTY")
            game.take_object("PUTTY")
            game.tell("The viscous material oozes into your hand.")
        elif game.bit(cmd.prso, "OPENBIT"):
            game.tell("The tube is apparently empty.")
        else:
            game.tell("The tube is closed.")
        return True
    return False


@room_action("RESERVOIR-SOUTH")
def reservoir_south(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        if game.flag("LOW-TIDE"):
            game.tell("You are in a long room, to the north of which was formerly a reservoir.")
            game.tell(_string(game, "RESDESC"))
        else:
            game.tell("You are in a long room on the south shore of a large reservoir.")
        game.tell(
            "There is a western exit, a passageway south, and a steep pathway\n"
            "climbing up along the edge of a cliff."
        )
        return True
    return False


@room_action("RESERVOIR")
def reservoir(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        if game.flag("LOW-TIDE"):
            game.tell(
                "You are on what used to be a large reservoir, but which is now a large\n"
                "mud pile.  There are 'shores' to the north and south."
            )
        else:
            game.tell(_string(game, "RESER-DESC"))
        return True
    return False


@room_action("RESERVOIR-NORTH")
def reservoir_north(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        if game.flag("LOW-TIDE"):
            game.tell(
                "You are in a large cavernous room, the south of which was formerly\na reservoir."
            )
            game.tell(_string(game, "RESDESC"))
        else:
            game.tell("You are in a large cavernous room, north of a large reservoir.")
        game.tell("There is a tunnel leaving the room to the north.")
        return True
    return False


@room_action("CLIFF-FUNCTION")
def cliff_function(game: Game, verb: str) -> bool:
    """CLIFF-FUNCTION: the raft deflates behind you unless you are carrying it inflated."""
    game.set_flag("DEFLATE", "RBOAT" not in game.contents_of(PLAYER))
    return False


@object_action("WCLIF-OBJECT")
def white_cliffs(game: Game, cmd: Command) -> bool:
    if cmd.verb in ("CLUP", "CLDN", "CLUDG"):
        game.tell("The cliff is too steep for climbing.")
        return True
    return False


@room_action("FALLS-ROOM")
def falls_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(
            "You are at the top of Aragain Falls, an enormous waterfall with a\n"
            "drop of about 450 feet.  The only path here is on the north end."
        )
        if game.flag("RAINBOW"):
            game.tell("A solid rainbow spans the falls.")
        else:
            game.tell("A beautiful rainbow can be seen over the falls and to the east.")
        return True
    return False


@room_action("OVER-FALLS")
def over_falls(game: Game, verb: str) -> bool:
    """OVER-FALLS: going over the falls in a raft is fatal."""
    if verb == "LOOK":
        return True
    return jigs_up(game, _string(game, "OVER-FALLS-STR1"))


@room_action("RIVR4-ROOM")
def rivr4_room(game: Game, verb: str) -> bool:
    """RIVR4-ROOM: carrying the buoy, you feel something funny about it (once)."""
    if "BUOY" in game.contents_of(PLAYER) and game.state.globals.get("BUOY-FLAG", True):
        game.tell("Something seems funny about the feel of the buoy.")
        game.set_flag("BUOY-FLAG", False)
        return True
    return False


@object_action("STICK-FUNCTION")
def stick_function(game: Game, cmd: Command) -> bool:
    """STICK-FUNCTION: waving the stick at the falls makes the rainbow solid."""
    if cmd.verb != "WAVE":
        return False
    here = game.state.location
    if here in ("FALLS", "POG"):
        if not game.flag("RAINBOW"):
            game.set_bit("POT", "OVISON")
            game.tell(
                "Suddenly, the rainbow appears to become solid and, I venture,\n"
                "walkable (I think the giveaway was the stairs and bannister)."
            )
            game.set_flag("RAINBOW", True)
        else:
            game.tell("The rainbow seems to have become somewhat run-of-the-mill.")
            game.set_flag("RAINBOW", False)
        return True
    if here == "RAINB":
        game.set_flag("RAINBOW", False)
        return jigs_up(
            game,
            "The structural integrity of the rainbow seems to have left it,\n"
            "leaving you about 450 feet in the air, supported by water vapor.",
        )
    if cmd.prsi == "LUNGS":
        game.tell("You don't have enough lung power to inflate it.")
        return True
    if cmd.prsi is None:
        # the source's last clause names PRSI, which `wave stick` does not have
        return False
    game.tell(f"With a {_name(game, cmd.prsi)}?  Surely you jest!")
    return True
