"""The outdoors: the house seen from outside, the clearing, the forest and its tree, the egg and
the canary, the sand and the mat (act1.mud, act2.mud, act3.mud). Importing this module registers
them."""

from __future__ import annotations

from phork.engine.death import jigs_up
from phork.engine.describe import room_info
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


@object_action("MAT-FUNCTION")
def mat_function(game: Game, cmd: Command) -> bool:
    """MAT-FUNCTION: whatever lies on the mat falls off when it is moved."""
    state = game.state
    if cmd.verb == "PTUND" and cmd.prsi == "PDOOR":
        assert cmd.prso is not None
        game.tell("The mat fits easily under the door.")
        game.remove(cmd.prso)
        game.insert(cmd.prso, room_holder(state.location))
        game.set_flag("MUD", True)
        return True
    if cmd.verb in ("TAKE", "MOVE", "PULL") and state.matobj is not None:
        lying = state.matobj
        state.matobj = None
        game.remove(lying)
        game.insert(lying, room_holder(state.location))
        game.tell(f"As the mat is moved, a {_name(game, lying)} falls from it and onto the floor.")
    return False


def leaves_appear(game: Game) -> bool:
    """LEAVES-APPEAR: moving the leaves shows the grating."""
    if not game.bit("GRATE", "OPENBIT") and not game.flag("GRATE-REVEALED"):
        game.tell("A grating appears on the ground.")
        game.set_bit("GRATE", "OVISON")
        game.set_flag("GRATE-REVEALED", True)
    return False


@object_action("LEAF-PILE")
def leaf_pile(game: Game, cmd: Command) -> bool:
    prso = cmd.prso
    assert prso is not None
    if cmd.verb == "BURN":
        leaves_appear(game)
        if (game.holder_of(prso) or "").startswith("R:"):
            game.tell("The leaves burn and the neighbors start to complain.")
            game.remove(prso)
        else:
            game.remove(prso)
            return jigs_up(
                game,
                "The sight of someone carrying a pile of burning leaves so offends\n"
                "the neighbors that they come over and put you out.",
            )
        return True
    if cmd.verb == "MOVE":
        game.tell("Done.")
        leaves_appear(game)
        return True
    if cmd.verb == "TAKE":
        return leaves_appear(game)
    if cmd.verb == "LKUND" and not game.flag("GRATE-REVEALED"):
        game.tell("Underneath the pile of leaves is a grating.")
        return True
    return False


@object_action("HOUSE-FUNCTION")
def house_function(game: Game, cmd: Command) -> bool:
    here = game.state.location
    if here[1:] != "HOUS":
        if cmd.verb == "FIND":
            if here == "CLEAR":
                game.tell("It seems to be to the southwest.")
            else:
                game.tell("It was just here a minute ago....")
        else:
            game.tell("You're not at the house.")
        return True
    if cmd.verb == "FIND":
        game.tell("It's right in front of you.  Are you blind or something?")
    elif cmd.verb == "LKAT":
        game.tell(
            "The house is a beautiful colonial house which is painted white.\n"
            "It is clear that the owners must have been extremely wealthy."
        )
    elif cmd.verb == "GTHRO":
        if here != "EHOUS":
            game.tell("I can't see how to get in from here.")
        elif game.bit("WINDO", "OPENBIT"):
            game.goto("KITCH")
            room_info(game, 3)
        else:
            game.tell("The window is closed.")
    elif cmd.verb == "BURN":
        game.tell("You must be joking.")
    else:
        return False
    return True


@room_action("CLEARING")
def clearing(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell("You are in a clearing, with a forest surrounding you on the west\nand south.")
        if game.bit("GRATE", "OPENBIT"):
            game.tell("There is an open grating, descending into darkness.")
        elif game.flag("GRATE-REVEALED"):
            game.tell("There is a grating securely fastened into the ground.")
        return True
    return False


@room_action("MAZE-11")
def maze_11(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(
            "You are in a small room near the maze. There are twisty passages\n"
            "in the immediate vicinity."
        )
        if game.bit("GRATE", "OPENBIT"):
            game.tell("Above you is an open grating with sunlight pouring in.")
        elif game.flag("GRUNLOCK"):
            game.tell("Above you is a grating.")
        else:
            game.tell("Above you is a grating locked with a skull-and-crossbones lock.")
        return True
    return False


def in_forest(game: Game) -> bool:
    return "FORE" in game.state.location or game.state.location == "TREE"


@room_action("FOREST-ROOM")
def forest_room(game: Game, verb: str) -> bool:
    """FOREST-ROOM: now and then a song bird is heard while you are in the forest."""
    if verb == "C-INT":
        if not in_forest(game):
            game.clock_disable("FORIN")
        elif game.prob(10):
            game.tell("You hear in the distance the chirping of a song bird.")
    elif verb == "GO-IN":
        game.clock_int("FORIN", -1, enable=True)
    return False


@room_action("TREE-ROOM")
def tree_room(game: Game, verb: str) -> bool:
    ground = room_holder("FORE3")
    if verb == "LOOK":
        game.tell(_string(game, "TREE-DESC"))
        if len(game.contents_of(ground)) > 1:
            game.remove("FTREE")
            names = [f"a {_name(game, i)}" for i in game.contents_of(ground)]
            if len(names) > 1:
                names[-1] = f"and {names[-1]}"
            game.tell("On the ground below you can see:  " + ", ".join(names) + ".")
            game.insert("FTREE", ground)
    elif verb == "GO-IN":
        game.clock_int("FORIN", -1, enable=True)
    elif verb == "DROP":
        egg = "EGG"
        for item in list(game.contents_of(room_holder("TREE"))):
            if item == egg:
                game.remove(item)
                egg = "BEGG"
                game.tell("The egg falls to the ground, and is seriously damaged.")
                game.state.otval["BCANA"] = 1
                game.state.otval[egg] = 2
                game.insert(egg, ground)
            elif item not in ("TTREE", "NEST"):
                game.remove(item)
                game.insert(item, ground)
                game.tell(f"The {_name(game, item)} falls to the ground.")
    return False


@object_action("BIRD-OBJECT")
def bird_object(game: Game, cmd: Command) -> bool:
    if cmd.verb == "EXAMI":
        game.tell("I can't see any songbird here.")
    elif cmd.verb == "FIND":
        game.tell("The songbird is not here, but is probably nearby.")
    else:
        return False
    return True


@object_action("GROUND-FUNCTION")
def ground_function(game: Game, cmd: Command) -> bool:
    if game.state.location == "BEACH":
        return sand_function(game, cmd)
    if cmd.verb == "DIG":
        game.tell("The ground is too hard for digging here.")
        return True
    return False


@object_action("SAND-FUNCTION")
def sand_function(game: Game, cmd: Command) -> bool:
    """SAND-FUNCTION: digging in the sand for the statue is dangerous."""
    if cmd.verb != "DIG":
        return False
    counters = game.state.counters
    count = counters["BEACH-DIG"] = counters.get("BEACH-DIG", 0) + 1
    if count > 4:
        counters["BEACH-DIG"] = 0
        if "STATU" in game.contents_of(room_holder(game.state.location)):
            game.clear_bit("STATU", "OVISON")
        return jigs_up(game, "The hole collapses, smothering you.")
    if count == 4:
        if not game.bit("STATU", "OVISON"):
            game.tell("You can see a small statue here in the sand.")
            game.set_bit("STATU", "OVISON")
    else:
        digs = game.world.strings["BDIGS"]
        game.tell(digs[count - 1])
    return True


@object_action("GUANO-FUNCTION")
def guano_function(game: Game, cmd: Command) -> bool:
    if cmd.verb != "DIG":
        return False
    counters = game.state.counters
    count = counters["GUANO-DIG"] = counters.get("GUANO-DIG", 0) + 1
    if count > 3:
        game.tell("This is getting you nowhere.")
    else:
        game.tell(game.world.strings["CDIGS"][count - 1])
    return True


def bad_egg(game: Game) -> bool:
    """BAD-EGG: the egg is broken open, and the canary in it with it."""
    if game.holder_of("GCANA") == object_holder("EGG"):
        game.tell(str(game.prop("BCANA", "ODESCO")))
        game.state.otval["BCANA"] = 1
    else:
        game.remove("BCANA")
    game.state.otval["BEGG"] = 2
    holder = game.holder_of("EGG") or PLAYER
    if holder.startswith("R:"):
        game.insert("BEGG", room_holder(game.state.location))
    elif holder.startswith("O:"):
        game.insert("BEGG", holder)
    else:
        game.take_object("BEGG")
    game.remove("EGG")
    return True


@object_action("EGG-OBJECT")
def egg_object(game: Game, cmd: Command) -> bool:
    if cmd.verb == "OPEN" and cmd.prso == "EGG":
        prsi = cmd.prsi
        if game.bit("EGG", "OPENBIT"):
            game.tell("The egg is already open.")
        elif prsi is None:
            game.tell("There is no obvious way to open the egg.")
        elif prsi == "HANDS":
            game.tell("I doubt you could do that without damaging it.")
        elif game.bit(prsi, "WEAPONBIT") or game.bit(prsi, "TOOLBIT"):
            game.tell(
                "The egg is now open, but the clumsiness of your attempt has seriously\n"
                "compromised its esthetic appeal."
            )
            return bad_egg(game)
        elif game.bit("EGG", "FIGHTBIT"):
            game.tell(f"Not to say that using the {_name(game, prsi)} isn't original too...")
        else:
            game.tell(f"The concept of using a {_name(game, prsi)} is certainly original.")
            game.set_bit("EGG", "FIGHTBIT")
        return True
    if cmd.verb in ("OPEN", "POKE", "MUNG"):
        game.tell(
            "Your rather indelicate handling of the egg has caused it some damage.\n"
            "The egg is now open."
        )
        return bad_egg(game)
    return False


@object_action("CANARY-OBJECT")
def canary_object(game: Game, cmd: Command) -> bool:
    if cmd.verb != "WIND":
        return False
    if cmd.prso == "GCANA":  # SFIND-OBJ "CANAR" is the first of the two canaries
        if not game.flag("SING-SONG") and in_forest(game):
            game.tell(_string(game, "OPERA"))
            game.set_flag("SING-SONG", True)
            here = game.state.location
            game.insert("BAUBL", room_holder("FORE3" if here == "TREE" else here))
        else:
            game.tell("The canary chirps blithely, if somewhat tinnily, for a short time.")
    else:
        game.tell("There is an unpleasant grinding noise from inside the canary.")
    return True
