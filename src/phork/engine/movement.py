"""Verbs about going somewhere: enter, climb, follow, stay, and telling someone
to do something (act3.mud, act4.mud, rooms.mud). Importing this module registers them.

Most of them end by walking: the source rewrites the command into WALK with a direction and
calls WALK, and so do these (`go`). The dungeon master's following is part of the end game
and is not ported.
"""

from __future__ import annotations

from phork.engine.actors import acting_as
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import MissingAction, verb
from phork.engine.verbs import walk


def go(game: Game, cmd: Command, direction: str) -> bool:
    """Turn the command into walking that way."""
    cmd.verb, cmd.direction, cmd.prso = "WALK", direction, None
    return walk(game, cmd)


@verb("ENTER")
def enter(game: Game, cmd: Command) -> bool:
    """ENTER: walking in."""
    return go(game, cmd, "ENTER")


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
            game.tell(f"The {game.name(cmd.prso)} eludes you.")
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
    """COMMAND: telling a person to do something. An actor (the robot, the dungeon master) runs
    the words between the quotes as commands of its own, then the words after them go on as the
    player's."""
    prso = cmd.prso
    if prso is None:
        raise MissingAction("tell without a person")
    if game.winner is not None:
        game.tell("You cannot talk through another person!")
    elif game.object_action(cmd):
        pass
    elif game.bit(prso, "ACTORBIT"):
        words, after = game.quoted
        with acting_as(game, prso):
            tokens = words
            while True:
                game.quoted = ([], [])
                game._command(tokens)
                if game.finished or game.state.parse_cont is None or not game.lit():
                    game.state.parse_cont = None
                    break
                tokens = game.state.parse_cont
        if after:
            game.state.parse_cont = after
    elif game.bit(prso, "VICBIT"):
        game.tell(f"The {game.name(prso)} pays no attention.")
    else:
        game.tell("You cannot talk to that!")
    return True
