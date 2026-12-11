"""Core verb handlers. Importing this module registers them."""

from __future__ import annotations

from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import verb
from phork.model import PLAYER


def describe_room(game: Game) -> str:
    room = game.room
    lines = [room.name, room.description]
    lines += [f"There is a {o.name} here." for o in game.objects_at(room.id)]
    return "\n".join(lines)


@verb("look")
def look(game: Game, cmd: Command) -> str:
    return describe_room(game)


@verb("go")
def go(game: Game, cmd: Command) -> str:
    destination = game.room.exits.get(cmd.direct or "")
    if destination is None:
        return "You can't go that way."
    game.state.location = destination
    return describe_room(game)


@verb("examine")
def examine(game: Game, cmd: Command) -> str:
    if not cmd.direct:
        return "What do you want to examine?"
    obj = game.find_object(cmd.direct, where=(PLAYER, game.state.location))
    if obj is None:
        return f"You can't see any {cmd.direct} here."
    return obj.description


@verb("take")
def take(game: Game, cmd: Command) -> str:
    if not cmd.direct:
        return "What do you want to take?"
    if game.find_object(cmd.direct, where=(PLAYER,)):
        return "You already have that."
    obj = game.find_object(cmd.direct, where=(game.state.location,))
    if obj is None:
        return f"You can't see any {cmd.direct} here."
    if "TAKEABLE" not in obj.flags:
        return "You can't take that."
    game.state.object_locations[obj.id] = PLAYER
    return "Taken."


@verb("drop")
def drop(game: Game, cmd: Command) -> str:
    if not cmd.direct:
        return "What do you want to drop?"
    obj = game.find_object(cmd.direct, where=(PLAYER,))
    if obj is None:
        return "You don't have that."
    game.state.object_locations[obj.id] = game.state.location
    return "Dropped."


@verb("inventory")
def inventory(game: Game, cmd: Command) -> str:
    items = game.inventory()
    if not items:
        return "You are empty-handed."
    return "\n".join(["You are carrying:", *(f"  A {o.name}" for o in items)])


@verb("quit")
def quit_game(game: Game, cmd: Command) -> str:
    game.finished = True
    return "Goodbye."
