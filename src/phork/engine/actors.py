"""Actors: the people who obey "tell robot 'push the button'" (ADV in the source).

The source has one structure per actor (the robot, the dungeon master) with its own room,
inventory, vehicle and action routine, and every verb works on `,WINNER`, whoever that is. The
verbs here work on the player's slots, so while an actor acts the player's room, inventory,
vehicle and action routine are parked and the actor's are put in their place. Whatever a verb
does then is done to the actor, which is what the source does. `Game.winner` is the actor's
object (None for the player).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from phork.model import PLAYER, room_holder

if TYPE_CHECKING:
    from phork.engine.game import Game

# The routine that sees every command an actor is told to do (AACTION), by actor object
ACTOR_ACTIONS = {"ROBOT": "ROBOT-ACTOR", "MASTE": "MASTER-ACTOR"}
GRAVE = "FCHMP"  # where a dead actor's room is set


def actor_holder(actor: str) -> str:
    return f"A:{actor}"


@dataclass
class Slots:
    """What belongs to the player or to an actor: AROOM, AOBJS, AVEHICLE and AACTION."""

    location: str
    inventory: list[str]
    vehicle: str | None
    action: str | None


def _take(game: Game) -> Slots:
    state = game.state
    return Slots(state.location, state.contents.get(PLAYER, []), state.vehicle, state.player_action)


def _put(game: Game, slots: Slots) -> None:
    state = game.state
    state.location = slots.location
    state.contents[PLAYER] = slots.inventory
    state.vehicle = slots.vehicle
    state.player_action = slots.action


@contextmanager
def acting_as(game: Game, actor: str) -> Iterator[None]:
    """Run commands as the actor: its room is the one its object lies in."""
    room = game.room_of(actor) or GRAVE
    inventory = game.state.contents.get(actor_holder(actor), [])
    parked = _take(game)
    _put(game, Slots(room, inventory, None, ACTOR_ACTIONS[actor]))
    game.parked, game.winner = parked, actor
    try:
        yield
    finally:
        game.state.contents[actor_holder(actor)] = game.state.contents.get(PLAYER, [])
        _put(game, game.parked or parked)  # as_player may have moved the player meanwhile
        game.parked, game.winner = None, None


@contextmanager
def as_player(game: Game) -> Iterator[None]:
    """Step out of an actor's turn for a moment, to do something to the player."""
    actor = game.winner
    if actor is None:
        yield
        return
    player_slots = game.parked
    assert player_slots is not None
    actor_slots = _take(game)
    _put(game, player_slots)
    game.parked, game.winner = actor_slots, None
    try:
        yield
    finally:
        game.parked = _take(game)
        _put(game, actor_slots)
        game.winner = actor


def move_actor(game: Game, actor: str, room: str) -> None:
    """GOTO for an actor: its object moves to the room."""
    game.remove(actor)
    game.insert(actor, room_holder(room))
