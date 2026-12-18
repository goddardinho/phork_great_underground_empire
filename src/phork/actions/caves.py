"""The carousel and magnet rooms and the coal chute: rooms whose exits do something other than
lead to one place (act1.mud, act3.mud, act4.mud). Importing this module registers them."""

from __future__ import annotations

from phork.engine.death import jigs_up
from phork.engine.describe import room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import exit_action, object_action, room_action
from phork.model import room_holder


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


@room_action("CAROUSEL-ROOM")
def carousel_room(game: Game, verb: str) -> bool:
    if verb == "GO-IN" and game.flag("CAROUSEL-ZOOM"):
        return jigs_up(game, _string(game, "SPINDIZZY"))
    if verb == "LOOK":
        game.tell("You are in a circular room with passages off in eight directions.")
        if not game.flag("CAROUSEL-FLIP"):
            game.tell("Your compass needle spins wildly, and you can't get your bearings.")
        return True
    return False


@exit_action("CAROUSEL-EXIT")
def carousel_exit(game: Game) -> str | bool:
    """CAROUSEL-EXIT: while the room spins, every way out is a random one."""
    if game.flag("CAROUSEL-FLIP"):
        return False
    game.tell("Unfortunately, it is impossible to tell directions in here.")
    return carousel_out(game)


@exit_action("CAROUSEL-OUT")
def carousel_out(game: Game) -> str | bool:
    """CAROUSEL-OUT: one of the first eight exits, picked at random; if it is a conditional
    exit its room is where you go, whether or not its flag is set."""
    exits = list(game.room.exits.values())
    chosen = exits[game.rng.randrange(8)]
    return chosen.to or False if chosen.kind == "conditional" else False


@room_action("MAGNET-ROOM")
def magnet_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(
            "You are in a room with a low ceiling which is circular in shape. \n"
            "There are exits to the east and the southeast."
        )
        return True
    if verb == "GO-IN" and game.flag("CAROUSEL-FLIP"):
        if game.flag("CAROUSEL-ZOOM"):
            return jigs_up(game, _string(game, "SPINDIZZY"))
        game.tell("As you enter, your compass starts spinning wildly.")
    return False


@exit_action("MAGNET-ROOM-EXIT")
def magnet_room_exit(game: Game) -> str | bool:
    direction = game.cmd.direction if game.cmd is not None else None
    if game.flag("CAROUSEL-FLIP"):
        game.tell("You cannot get your bearings...")
        return "CMACH" if game.prob(50) else "ALICE"
    if direction == "EAST":
        return "CMACH"
    if direction in ("SE", "EXIT"):
        return "ALICE"
    return False


@room_action("CMACH-ROOM")
def cmach_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "CMACH-DESC"))
        return True
    return False


@exit_action("SLIDE-EXIT")
def slide_exit(game: Game) -> str | bool:
    """SLIDE-EXIT: down the rope tied to the timbers is a slow slide; otherwise the chute."""
    if game.state.timber_tie is not None:
        game.tell(_string(game, "SLIPPERY"))
        weight = max(game.weight(game.contents_of("PLAYER")), 1)  # MDL would divide by zero
        game.clock_int("SLDIN", max(100 // weight, 2), enable=True)
        return "SLID1"
    return "CELLA"


def go_and_look(game: Game, room: str) -> None:
    """GO&LOOK: go there and describe it in full, without counting the room as seen."""
    seen = room in game.state.seen_rooms
    game.goto(room)
    room_info(game, 3)
    if not seen:
        game.state.seen_rooms.discard(room)


@object_action("SLIDE-CINT")
def slide_cint(game: Game, cmd: Command) -> bool:
    """SLIDE-CINT: the rope slips from your grasp."""
    here = game.state.location
    if here == "SLIDE" or "SLID" not in here:
        return False
    game.tell("The rope slips from your grasp and you tumble to the cellar.")
    go_and_look(game, "CELLA")
    return True


@room_action("SLIDE-ROOM")
def slide_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "SLIDE-DESC"))
        if (tie := game.state.timber_tie) is not None:
            game.tell(
                f"A {game.obj(tie).name} is lying on the ground here.  Tied to it is a piece\n"
                "of rope, which is dangling down the slide."
            )
        return True
    return False


def slider(game: Game, object_id: str) -> None:
    """SLIDER: whatever lies on the slide falls to the cellar."""
    if not game.bit(object_id, "TAKEBIT"):
        game.tell(game.pick_one("YUKS"))
        return
    game.tell(f"The {game.obj(object_id).name} falls through the slide and is gone.")
    game.remove(object_id)
    if object_id != "WATER":
        game.insert(object_id, room_holder("CELLA"))


@room_action("INSLIDE")
def inslide(game: Game, verb: str) -> bool:
    """INSLIDE: in the slide itself, everything on the floor falls."""
    for object_id in list(game.contents_of(room_holder(game.state.location))):
        slider(game, object_id)
    return False


@room_action("SLEDG-ROOM")
def sledg_room(game: Game, verb: str) -> bool:
    """SLEDG-ROOM: the ledge at the bottom of the slide solves the puzzle."""
    if verb == "GO-IN":
        game.set_flag("SLIDE-SOLVE", True)
        game.clock_disable("SLDIN")
    return False
