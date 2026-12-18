"""Verbs about going somewhere: enter, go through, climb, follow, stay, and telling someone
to do something (act3.mud, act4.mud, rooms.mud). Importing this module registers them.

Most of them end by walking: the source rewrites the command into WALK with a direction and
calls WALK, and so do these (`go`). The curtain in the Bank of Zork (SCOL) and the dungeon
master's following are part of the end game and are not ported.
"""

from __future__ import annotations

from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import MissingAction, verb
from phork.engine.verbs import walk
from phork.model import room_holder

SCOL = "SCOL"  # the curtain of light
SCOL_WALL = "WNORT"


def go(game: Game, cmd: Command, direction: str) -> bool:
    """Turn the command into walking that way."""
    cmd.verb, cmd.direction, cmd.prso = "WALK", direction, None
    return walk(game, cmd)


@verb("ENTER")
def enter(game: Game, cmd: Command) -> bool:
    """ENTER: walking in."""
    return go(game, cmd, "ENTER")


@verb("GTHRO")
def through(game: Game, cmd: Command) -> bool:
    """THROUGH: going through or into an object: a vehicle is boarded, the rest is refused."""
    prso = cmd.prso
    if prso is None:
        raise MissingAction("go through without an object")
    if game.object_action(cmd):
        return True
    if game.bit(prso, "VEHBIT"):
        return game.perform_verb("BOARD", prso)
    if prso == SCOL or (game.state.location == "BKBOX" and prso == SCOL_WALL):
        raise MissingAction("the curtain of light (SCOL-THROUGH)")
    if not game.bit(prso, "TAKEBIT"):
        game.tell(f"You hit your head against the {game.obj(prso).name} as you attempt this feat.")
    elif prso not in game.contents_of(room_holder(game.state.location)):
        game.tell("That would involve quite a contortion!")
    else:
        game.tell(game.pick_one("YUKS"))
    return True


def climb(game: Game, cmd: Command, direction: str, no_object: bool = False) -> bool:
    """CLIMB-UP: climbing something that can be climbed is walking up (or down)."""
    prso = cmd.prso
    climbable = no_object or (prso is not None and game.bit(prso, "CLIMBBIT"))
    if game.object_action(cmd):
        return True
    if climbable and direction in game.room.exits:
        return go(game, cmd, direction)
    if climbable:
        game.tell("You can't go that way.")
    elif prso is not None and "WALL" in game.obj(prso).names:
        game.tell("Climbing the walls is of no avail.")
    else:
        game.tell("Bizarre!")
    return True


@verb("CLUP")
def climb_up(game: Game, cmd: Command) -> bool:
    return climb(game, cmd, "UP")


@verb("CLDN")
def climb_down(game: Game, cmd: Command) -> bool:
    return climb(game, cmd, "DOWN")


@verb("CLUDG")
def climb_foo(game: Game, cmd: Command) -> bool:
    """CLIMB-FOO: "climb" and an object that can be climbed: up is the way."""
    return climb(game, cmd, "UP", no_object=True)


@verb("FOLLO")
def follow(game: Game, cmd: Command) -> bool:
    """FOLLOW: said by the player, it does nothing. (The dungeon master follows the player when
    told to; that needs the end game.)"""
    if cmd.prso is not None:
        if game.bit(cmd.prso, "VILLAIN"):
            game.tell(f"The {game.obj(cmd.prso).name} eludes you.")
        else:
            game.tell("I don't enjoy leading crazies through the dungeon.")
    else:
        game.tell("Ok.")
    return True


@verb("STAY")
def stay(game: Game, cmd: Command) -> bool:
    """STAY: only the dungeon master can be told to stay."""
    game.tell("You will be lost without me.")
    return True


@verb("TELL")
def command(game: Game, cmd: Command) -> bool:
    """COMMAND: telling a person to do something. The people who obey (the robot, the dungeon
    master) are not ported."""
    prso = cmd.prso
    if prso is None:
        raise MissingAction("tell without a person")
    if game.object_action(cmd):
        return True
    if game.bit(prso, "ACTORBIT"):
        raise MissingAction(f"commands to {prso} (an actor)")
    if game.bit(prso, "VICBIT"):
        game.tell(f"The {game.obj(prso).name} pays no attention.")
    else:
        game.tell("You cannot talk to that!")
    return True
