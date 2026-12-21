"""The dungeon master (act4.mud): the keeper of the end game who follows you through the
corridors, what he will do when told to, and the narrow corridor he waits in. Importing this
module registers them.

He is an actor like the robot (see engine/actors.py): "tell master 'push button'" runs the words
as commands of his, and `MASTER-ACTOR` sees them first.
"""

from __future__ import annotations

from phork.engine.actors import GRAVE
from phork.engine.death import jigs_up
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action, verb
from phork.model import room_holder

# MASTER-ACTIONS in dung.mud: the verbs he will perform
MASTER_ACTIONS = frozenset(
    {
        "TAKE",
        "DROP",
        "PUT",
        "THROW",
        "PUSH",
        "TURN",
        "TRNTO",
        "SPIN",
        "FOLLO",
        "STAY",
        "OPEN",
        "CLOSE",
        "KILL",
    }
)
CELLS_ROOMS = ("CELL", "PCELL")  # where he will not follow you


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def door_state(game: Game, door: str) -> str:
    """DPR: "open." or "closed.", the end of many a description."""
    return "open." if game.bit(door, "OPENBIT") else "closed."


@object_action("MASTER-FUNCTION")
def master_function(game: Game, cmd: Command) -> bool:
    """MASTER-FUNCTION: what is done to the dungeon master himself."""
    if game.state.location in ("PCELL", "NCELL"):
        game.tell("He can't hear you." if cmd.verb == "TELL" else "He is not here.")
        return True
    if cmd.verb == "ATTAC":
        return jigs_up(game, _string(game, "MASTER-ATTACK"))
    if cmd.verb == "TAKE":
        game.tell("'I'm willing to accompany you, but not ride in your pocket!'")
        return True
    return False


@object_action("MASTER-ACTOR")
def master_actor(game: Game, cmd: Command) -> bool:
    """MASTER-ACTOR: the dungeon master's own routine, which sees whatever he is told to do. He
    says nothing until the wooden door is open, will not walk anywhere, and does what the verbs
    in `MASTER_ACTIONS` ask."""
    here = game.state.location
    if not game.bit("QDOOR", "OPENBIT"):
        game.tell("There is no reply.")
    elif cmd.verb == "WALK":
        if (cmd.direction in ("SOUTH", "ENTER") and here == "NCORR") or (
            cmd.direction in ("NORTH", "ENTER") and here == "SCORR"
        ):
            game.tell("'I am not permitted to enter the prison cell.'")
        else:
            game.tell("'I prefer to stay where I am, thank you.'")
    elif cmd.verb in MASTER_ACTIONS:
        if cmd.verb not in ("STAY", "FOLLO"):
            game.tell("'If you wish,' he replies.")
        return False
    else:
        game.tell("'I cannot perform that action for you.'")
    return True


@object_action("FOLLOW")
def follow_clock(game: Game, cmd: Command) -> bool:
    """FOLLOW (the clock FOLIN): every move the dungeon master comes to where you are, except
    into the cells, where you are told that he does not."""
    state = game.state
    here = state.location
    master_room = game.room_of("MASTE") or GRAVE
    if here == master_room:
        return True
    if here not in CELLS_ROOMS:
        game.remove("MASTE")
        game.insert("MASTE", room_holder(here))
        state.fol_flag = True
        beside = any(
            exit_.kind == "room" and exit_.to == here
            for exit_ in game.world.rooms[master_room].exits.values()
        )
        game.tell(
            "The dungeon master follows you." if beside else "The dungeon master catches up to you."
        )
    elif state.fol_flag:
        game.tell("You notice that the dungeon master does not follow.")
        state.fol_flag = False
    return True


@verb("FOLLO")
def follow(game: Game, cmd: Command) -> bool:
    """FOLLOW: told to the dungeon master it makes him follow you; said by the player it does
    nothing."""
    if game.winner == "MASTE":
        game.clock_int("FOLIN", -1)
        game.tell("The dungeon master answers, 'I will follow.'")
    elif cmd.prso is not None:
        if game.bit(cmd.prso, "VILLAIN"):
            game.tell(f"The {game.name(cmd.prso)} eludes you.")
        else:
            game.tell("I don't enjoy leading crazies through the dungeon.")
    else:
        game.tell("Ok.")
    return True


@verb("STAY")
def stay(game: Game, cmd: Command) -> bool:
    """STAY: told to the dungeon master it makes him stay where he is."""
    if game.winner == "MASTE":
        game.clock_int("FOLIN", 0)
        game.tell("The dungeon master says, 'I will stay.'")
    elif game.winner is None:
        game.tell("You will be lost without me.")
    return True


@room_action("BDOOR-FUNCTION")
def bdoor_function(game: Game, verb: str) -> bool:
    """BDOOR-FUNCTION: the narrow corridor behind the wooden door, where he waits; once you are
    in it he follows you."""
    if verb == "GO-IN":
        game.clock_int("FOLIN", -1, enable=True)
        return True
    if verb == "LOOK":
        game.tell(
            "You are in a narrow north-south corridor.  At the south end is a door\n"
            "and at the north end is an east-west corridor.  The door is "
            + door_state(game, "QDOOR")
        )
        return True
    return False
