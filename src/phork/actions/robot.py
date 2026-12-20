"""The robot, the carousel's buttons and the cage (act3.mud). Importing this module registers them.

Only the robot can push the buttons (the player is electrocuted), so the puzzle is worked by
telling the robot what to do: see engine/actors.py. Taking the crystal sphere springs a cage
around whoever reaches for it.
"""

from __future__ import annotations

from phork.engine.actors import actor_holder, as_player
from phork.engine.death import jigs_up
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import MissingAction, object_action, room_action
from phork.model import room_holder

# ROBOT-ACTIONS in dung.mud: the verbs the robot will perform
ROBOT_ACTIONS = frozenset({"WALK", "TAKE", "DROP", "PUT", "JUMP", "PUSH", "THROW", "TURN"})
GAS = "You are stopped by a cloud of poisonous gas."


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


@object_action("BUTTONS")
def buttons(game: Game, cmd: Command) -> bool:
    """BUTTONS: the square and round buttons start and stop the whirring, the triangular one
    turns the carousel over."""
    if cmd.verb != "PUSH":
        return False
    if game.winner is None:
        return jigs_up(game, "There is a giant spark and you are fried to a crisp.")
    if cmd.prso == "SQBUT":
        if game.flag("CAROUSEL-ZOOM"):
            game.tell("Nothing seems to happen.")
        else:
            game.set_flag("CAROUSEL-ZOOM", True)
            game.tell("The whirring increases in intensity slightly.")
        return True
    if cmd.prso == "RNBUT":
        if game.flag("CAROUSEL-ZOOM"):
            game.set_flag("CAROUSEL-ZOOM", False)
            game.tell("The whirring decreases in intensity slightly.")
        else:
            game.tell("Nothing seems to happen.")
        return True
    if cmd.prso == "TRBUT":
        game.set_flag("CAROUSEL-FLIP", not game.flag("CAROUSEL-FLIP"))
        if game.holder_of("IRBOX") == room_holder("CAROU"):
            game.tell("A dull thump is heard in the distance.")
            if game.bit("IRBOX", "OVISON"):
                game.clear_bit("IRBOX", "OVISON")
            else:
                game.set_bit("IRBOX", "OVISON")
                game.state.seen_rooms.discard("CAROU")
        else:
            game.tell("Click.")
        return True
    return False


@object_action("SPHERE-FUNCTION")
def sphere_function(game: Game, cmd: Command) -> bool:
    """SPHERE-FUNCTION: whoever reaches for the sphere is caged. If you do it with the robot
    beside you, you are both trapped for ten turns before the gas kills you; if you do it
    alone, or the robot does it, you or it die. Also the clock SPHIN."""
    trap = not game.flag("CAGE-SOLVE") and cmd.verb == "TAKE"
    if trap and game.winner is None:
        game.tell(_string(game, "CAGESTR"))
        if game.holder_of("ROBOT") == room_holder(game.state.location):
            game.goto("CAGED")
            game.remove("ROBOT")
            game.insert("ROBOT", room_holder("CAGED"))
            game.set_bit("ROBOT", "NDESCBIT")
            game.clock_int("SPHIN", 10)
            return True
        game.clear_bit("SPHER", "OVISON")
        game.mung_room("CAGER", GAS)
        return jigs_up(game, _string(game, "POISON"), True)
    if trap:
        here = game.state.location
        game.clear_bit("SPHER", "OVISON")
        jigs_up(game, _string(game, "ROBOT-CRUSH"))
        game.remove("ROBOT")
        assert cmd.prso is not None
        game.clear_bit(cmd.prso, "OVISON")
        game.insert("RCAGE", room_holder(here))
        return True
    if cmd.verb == "C-INT":
        game.mung_room("CAGER", GAS)
        return jigs_up(game, _string(game, "POISON"), True)
    if cmd.verb == "LKIN":
        raise MissingAction("object action PALANTIR (looking into the sphere)")
    return False


@room_action("CAGED-ROOM")
def caged_room(game: Game, verb: str) -> bool:
    if game.flag("CAGE-SOLVE"):
        game.state.location = "CAGER"
    return False


@object_action("ROBOT-ACTOR")
def robot_actor(game: Game, cmd: Command) -> bool:
    """ROBOT-ACTOR: the robot's own routine, which sees whatever it is told to do. Raising the
    cage frees you both; it will walk, take, drop, put, jump, push, throw and turn, and nothing
    else."""
    if cmd.verb == "RAISE" and cmd.prso == "CAGE":
        game.tell("The cage shakes and is hurled across the room.")
        game.clock_disable("SPHIN")
        with as_player(game):
            game.goto("CAGER")
        game.remove("CAGE")
        game.insert("CAGE", room_holder("CAGER"))
        game.set_bit("CAGE", "TAKEBIT")
        game.clear_bit("CAGE", "NDESCBIT")
        game.clear_bit("ROBOT", "NDESCBIT")
        game.set_bit("SPHER", "TAKEBIT")
        game.remove("ROBOT")
        game.insert("ROBOT", room_holder("CAGER"))
        game.state.location = "CAGER"
        game.set_flag("CAGE-SOLVE", True)
        return True
    if cmd.verb in ("EAT", "DRINK"):
        game.tell('"I am sorry but that action is difficult for a being with no mouth."')
        return True
    if cmd.verb == "READ":
        game.tell('"My vision is not sufficiently acute to read such small type."')
        return True
    if cmd.verb in ROBOT_ACTIONS:
        game.tell('"Whirr, buzz, click!"')
        return False
    game.tell('"I am only a stupid robot and cannot perform that command."')
    return True


@object_action("ROBOT-FUNCTION")
def robot_function(game: Game, cmd: Command) -> bool:
    """ROBOT-FUNCTION: the robot takes what it is given, and breaks if you hit it with
    something or throw it."""
    if cmd.verb == "GIVE":
        assert cmd.prso is not None
        game.remove(cmd.prso)
        game.insert(cmd.prso, actor_holder("ROBOT"))
        game.tell(
            f"The robot gladly takes the {game.name(cmd.prso)}\n"
            "and nods his head-like appendage in thanks."
        )
        return True
    if cmd.verb in ("THROW", "MUNG") and "ROBOT" in (cmd.prsi, cmd.prso):
        game.tell(_string(game, "ROBOTDIE"))
        game.remove(cmd.prsi if cmd.verb == "THROW" else cmd.prso)  # type: ignore[arg-type]
        return True
    return False
