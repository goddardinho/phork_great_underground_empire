"""The cells at the far end of the end game (act4.mud, "The end had come, and this was it; he
dropped her in the Flaming Pit"): eight prison cells that take turns in the slot between the
corridors, the dial and the button that choose which, and the treasury beyond the bronze door
of the fourth. Importing this module registers them.

The source has three rooms for them: "CELL", the one in the slot (`State.lcell` says which of
the eight it is), "PCELL" for the old cell you are carried away in and "NCELL" for the fourth.
The objects of the cells that are not in the slot are kept in `State.cells`.
"""

from __future__ import annotations

from phork.actions.house import open_close
from phork.actions.master import door_state
from phork.engine.actors import as_player
from phork.engine.death import finish
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import exit_action, object_action, room_action
from phork.model import room_holder

COBJS = ["CDOOR", "ODOOR"]  # what is in the cell in the slot
NOBJS = ["MDOOR", "ODOOR"]  # what is in the cell with the bronze door
POBJS = ["LDOOR"]  # what is in any other cell
NUMBERS = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4, "FIVE": 5, "SIX": 6, "SEVEN": 7, "EIGHT": 8}
NUMS = ("one", "two", "three", "four", "five", "six", "seven", "eight")


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def _stuff(game: Game, room: str, objects: list[str], doors: list[str]) -> None:
    """STUFF: the room holds the objects and then the doors."""
    game.state.contents[room_holder(room)] = (objects + doors) if objects else list(doors)


def cell_move(game: Game) -> None:
    """CELL-MOVE: the cell the dial points at comes into the slot, the one that was there goes
    away with what was left in it (and with you, if you are in it), and the doors close."""
    state = game.state
    new, old = state.pnumb, state.lcell
    game.clear_bit("CDOOR", "OPENBIT")
    game.clear_bit("ODOOR", "OPENBIT")
    if new == old:
        return
    left = [o for o in game.contents_of(room_holder("CELL")) if o not in COBJS]
    state.cells[old - 1] = list(left)
    _stuff(game, "CELL", list(state.cells[new - 1]), COBJS)
    state.cells[new - 1] = []
    if old == 4:
        _stuff(game, "NCELL", left, NOBJS)
    else:
        _stuff(game, "PCELL", left, POBJS)
    if new == 4:
        game.set_bit("ODOOR", "OVISON")
    else:
        game.clear_bit("ODOOR", "OVISON")
    if game.player_room == "CELL":
        with as_player(game):
            if old == 4:
                game.set_bit("ODOOR", "OVISON")
            game.goto("NCELL" if old == 4 else "PCELL")
    state.lcell = new


@object_action("DIALBUTTON")
def dial_button(game: Game, cmd: Command) -> bool:
    if cmd.verb != "PUSH":
        return False
    door_was_open = game.bit("CDOOR", "OPENBIT")
    cell_move(game)
    game.tell("The button depresses with a slight click, and pops back.")
    if door_was_open:
        game.tell("The cell door is now closed.")
    return True


@object_action("DIAL")
def dial(game: Game, cmd: Command) -> bool:
    """DIAL: the sundial's arrow is set to a number or spun."""
    if cmd.verb in ("SET", "PUT", "MOVE", "TRNTO"):
        if cmd.prsi is None:
            game.tell("You must specify what to set the dial to.")
        elif cmd.prsi in NUMBERS:
            game.state.pnumb = NUMBERS[cmd.prsi]
            game.tell(f"The dial now points to '{NUMS[game.state.pnumb - 1]}'.")
        else:
            game.tell("The dial face only contains numbers.")
        return True
    if cmd.verb == "SPIN":
        game.state.pnumb = 1 + game.rng.randrange(8)
        game.tell(f"The dial spins and comes to a stop pointing at '{NUMS[game.state.pnumb - 1]}'.")
        return True
    return False


@object_action("TAKE-FIVE")
def take_five(game: Game, cmd: Command) -> bool:
    """TAKE-FIVE: "take five" is a short rest."""
    if cmd.verb == "TAKE":
        return game.perform_verb("WAIT", None)
    return False


@room_action("PARAPET")
def parapet(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "PARAPET-DESC") + NUMS[game.state.pnumb - 1] + "'.")
        return True
    return False


@room_action("NCORR-ROOM")
def ncorr_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "EWC-DESC") + door_state(game, "CDOOR"))
        return True
    return False


@room_action("SCORR-ROOM")
def scorr_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(
            "You are in an east-west corridor which turns north at its eastern\n"
            "and western ends.  The walls of the corridor are marble.  An\n"
            "additional passage leads south at the center of the corridor."
        )
        if game.state.lcell == 4:
            game.tell(
                "In the center of the north wall of the passage is a bronze door\n"
                "which is " + door_state(game, "ODOOR")
            )
        return True
    return False


@room_action("CELL-ROOM")
def cell_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        outside = (
            "the east-west\ncorridor outside the open wooden door in front of you."
            if game.bit("CDOOR", "OPENBIT")
            else "only the flames\nand smoke of the pit out the small window in a closed door "
            "in front\nof you."
        )
        game.tell("You are in a featureless prison cell.  You can see " + outside)
        if game.state.lcell == 4:
            game.tell("Behind you is a bronze door which seems to be " + door_state(game, "ODOOR"))
        return True
    return False


@room_action("PCELL-ROOM")
def pcell_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(
            "You are in a featureless prison cell.  Its wooden door is securely\n"
            "fastened, and you can see only the flames and smoke of the pit out\n"
            "the small window."
        )
        return True
    return False


@room_action("NCELL-ROOM")
def ncell_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(
            "You are in a featureless prison cell.  Its wooden door is securely\n"
            "fastened, and you can see only the flames and smoke of the pit out\n"
            "its small window."
        )
        game.tell(
            "On the other side of the cell is a bronze door which seems to be\n"
            + door_state(game, "ODOOR")
        )
        return True
    return False


@object_action("CELL-DOOR")
def cell_door(game: Game, cmd: Command) -> bool:
    return open_close(game, "CDOOR", cmd, "The wooden door opens.", "The wooden door closes.")


@object_action("BRONZE-DOOR")
def bronze_door(game: Game, cmd: Command) -> bool:
    """BRONZE-DOOR: it can be seen (and opened) from the corridor and the cell when the fourth
    cell is in the slot, and from inside the fourth cell."""
    if cmd.verb not in ("OPEN", "CLOSE"):
        return False
    here = game.state.location
    in_ncell = here == "NCELL"
    if in_ncell or (game.state.lcell == 4 and here in ("CELL", "SCORR")):
        open_close(game, "ODOOR", cmd, "The bronze door opens.", "The bronze door closes.")
        if in_ncell and cmd.verb == "OPEN":
            game.tell(
                "On the other side of the door is a narrow passage which opens out\n"
                "into a larger area."
            )
    else:
        game.tell("I see no bronze door here.")
    return True


@object_action("LOCKED-DOOR")
def locked_door(game: Game, cmd: Command) -> bool:
    if cmd.verb == "OPEN":
        game.tell("The door is securely fastened.")
        return True
    return False


@exit_action("MAYBE-DOOR")
def maybe_door(game: Game) -> str | bool:
    """MAYBE-DOOR: the exit by the bronze door, which there is only when the fourth cell is in
    the slot."""
    if not game.bit("ODOOR", "OPENBIT"):
        game.tell(
            "The bronze door is closed." if game.state.lcell == 4 else "You can't go that way."
        )
        return True
    return False


@room_action("NIRVANA")
def nirvana(game: Game, verb: str) -> bool:
    """NIRVANA: the treasury of Zork, and the end."""
    if verb == "GO-IN":
        game.clear_bit("ODOOR", "OPENBIT")
        game.tell(_string(game, "WIN-TOTALLY"))
        finish(game)
        return True
    return False
