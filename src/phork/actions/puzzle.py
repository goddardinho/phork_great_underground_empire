"""The Chinese puzzle (act3.mud, "courtesy of Will Weng"): a sliding-wall maze of 8 by 8 cells
under the treasure room, its small rooms and the slit that takes the gold card. Importing this
module registers them.

The source has one room, "CP", whose list of objects is swapped for the cell's own each time
you move (CPOBJS): here `State.cp_objs` holds the other cells' objects and the room holds the
cell you are in, which is `State.cp_here`. Cells are numbered from 1, as in the source.
"""

from __future__ import annotations

from phork.actions.caves import go_and_look
from phork.engine.describe import room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import exit_action, object_action, room_action
from phork.model import room_holder

# CPEXITS: what each direction adds to the cell number, and CPWALLS: the same for the wall objects
STEPS = {"NORTH": -8, "SOUTH": 8, "EAST": 1, "WEST": -1, "NE": -7, "NW": -9, "SE": 9, "SW": 7}
WALLS = {"CPSWL": 8, "CPNWL": -8, "CPEWL": 1, "CPWWL": -1}
ENTRANCE = 10  # where the hole in the ceiling is
DOOR_CELL = 52  # where the steel door and the slit are
EXIT_LADDER = 11  # the cell where the ladder must end up for the way up (east of the entrance)


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def _cell(game: Game, number: int) -> int:
    return game.state.cp_grid[number - 1]


def _set_cell(game: Game, number: int, value: int) -> None:
    game.state.cp_grid[number - 1] = value


def _symbol(value: int) -> str:
    return "  " if value == 0 else "MM" if value == 1 else "SS"


def _corner(game: Game, number: int, column: int, row: int) -> str:
    """CP-CORNER: a diagonal neighbour you cannot see past the walls on either side of."""
    return "??" if column != 0 and row != 0 else _symbol(_cell(game, number))


def _where(game: Game) -> None:
    """CPWHERE: the eight cells around you."""
    here = game.state.cp_here
    north, south = _cell(game, here - 8), _cell(game, here + 8)
    east, west = _cell(game, here + 1), _cell(game, here - 1)
    game.tell(
        f"      |{_corner(game, here - 9, north, west)} {_symbol(north)} "
        f"{_corner(game, here - 7, north, east)}|"
    )
    game.tell(f"West  |{_symbol(west)} .. {_symbol(east)}|  East")
    game.tell(
        f"      |{_corner(game, here + 7, south, west)} {_symbol(south)} "
        f"{_corner(game, here + 9, south, east)}|"
    )
    if here == ENTRANCE:
        game.tell("In the ceiling above you is a large circular opening.")
    elif here == 37:
        game.tell("The center of the floor here is noticeably depressed.")
    elif here == DOOR_CELL:
        what = "opening" if game.flag("CPOUT") else "steel door"
        game.tell(
            f"The west wall here has a large {what} at its center.  On one\n"
            "side of the door is a small slit."
        )
    if east == -2:
        game.tell("There is a ladder here, firmly attached to the east wall.")
    if west == -3:
        game.tell("There is a ladder here, firmly attached to the west wall.")


def _go(game: Game, number: int) -> None:
    """CPGOTO: move to a cell, taking its objects out of storage and describing it."""
    state = game.state
    state.seen_rooms.discard("CP")
    if here_objects := list(game.contents_of(room_holder("CP"))):
        state.cp_objs[state.cp_here] = here_objects
    state.cp_here = number
    state.contents[room_holder("CP")] = state.cp_objs.pop(number, [])
    cmd = game.cmd
    typed = (cmd.verb, cmd.prso, cmd.prsi) if cmd is not None else None
    room_info(game, 3)
    if cmd is not None and typed is not None:
        cmd.verb, cmd.prso, cmd.prsi = typed


@exit_action("CPENTER")
def cp_enter(game: Game) -> str | bool:
    """CPENTER: down the hole, unless a wall has been pushed over it."""
    if game.flag("CPBLOCK"):
        game.tell("The way is blocked by sandstone.")
        return False
    game.state.cp_here = ENTRANCE
    game.goto("CP")
    return room_info(game)


@exit_action("CPEXIT")
def cp_exit(game: Game) -> str | bool:
    """CPEXIT: every way out of a cell. Orthogonal steps go where there is no wall, diagonal
    ones too if one of the two cells beside them is free."""
    assert game.cmd is not None
    direction = game.cmd.direction or ""
    here = game.state.cp_here
    if direction == "UP":
        if here != ENTRANCE:
            game.tell("There is no way up.")
        elif _cell(game, EXIT_LADDER) == -2:
            game.tell("With the help of the ladder, you exit the puzzle.")
            game.goto("CPANT")
        else:
            game.tell("The exit is too far above your head.")
        return True
    if here == DOOR_CELL and direction == "WEST":
        if not game.flag("CPOUT"):
            game.tell("The metal door bars the way.")
            return True
        game.goto("CPOUT")
        game.state.seen_rooms.discard("CP")
        return room_info(game)
    step = STEPS[direction]
    free = (
        abs(step) in (1, 8)
        or (step > 0 and (_cell(game, here + 8) == 0 or _cell(game, here + step - 8) == 0))
        or (step < 0 and (_cell(game, here - 8) == 0 or _cell(game, here + 8 + step) == 0))
    )
    if free and _cell(game, here + step) == 0:
        _go(game, here + step)
    else:
        game.tell("There is a wall there.")
    return True


@room_action("CP-ROOM")
def cp_room(game: Game, verb: str) -> bool:
    if verb == "GO-IN":
        game.state.cp_here = ENTRANCE if game.fromdir == "DOWN" else DOOR_CELL
        return True
    if verb == "LOOK":
        if game.flag("CPPUSH"):
            _where(game)
        else:
            warning = " It\nappears the thief was correct." if game.bit("WARNI", "TOUCHBIT") else ""
            game.tell(
                "You are in a small square room bounded to the north and west with\n"
                "marble walls and to the east and south with sandstone walls." + warning
            )
        return True
    return False


@room_action("CPOUT-ROOM")
def cp_out_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        what = "passage" if game.flag("CPOUT") else "metal door"
        game.tell(f"You are in a room with an exit to the north and a {what} to the east.")
        return True
    return False


@object_action("CPWALL-OBJECT")
def cp_wall(game: Game, cmd: Command) -> bool:
    """CPWALL-OBJECT: a marble wall slides if there is room behind it, and takes you with it."""
    if cmd.verb != "PUSH" or cmd.prso not in WALLS:
        return False
    here = game.state.cp_here
    step = WALLS[cmd.prso]
    target = here + step
    wall = _cell(game, target)
    beyond = target + step
    if wall == 0:
        game.tell("There is only a passage in that direction.")
    elif wall == 1 or _cell(game, beyond) != 0:
        game.tell("The wall does not budge.")
    else:
        game.tell("The wall slides forward and you follow it")
        game.tell(" to this position:" if game.flag("CPPUSH") else _string(game, "COMPLEX-DESC"))
        game.set_flag("CPPUSH", True)
        _set_cell(game, target, 0)
        _set_cell(game, beyond, wall)
        if beyond == ENTRANCE:
            game.set_flag("CPBLOCK", True)
        _go(game, target)
    return True


@object_action("CPLADDER-OBJECT")
def cp_ladder(game: Game, cmd: Command) -> bool:
    """CPLADDER-OBJECT: a ladder against the east wall (-2) or the west wall (-3) of your cell.
    Only the first, in the entrance cell, leads out through the ceiling."""
    here = game.state.cp_here
    works = _cell(game, here + 1) == -2
    if not (works or _cell(game, here - 1) == -3):
        game.tell("I can't see any ladder here.")
    elif cmd.verb not in ("CLUP", "CLUDG"):
        game.tell("Come, come!")
    elif works and here == ENTRANCE:
        game.set_flag("CPSOLVE", True)
        go_and_look(game, "CPANT")
    else:
        game.tell("You hit your head on the ceiling and fall off the ladder.")
    return True


@object_action("CPSLT-OBJECT")
def cp_slot(game: Game, cmd: Command) -> bool:
    """CPSLT-OBJECT: the slit beside the steel door swallows what is put in it; the gold card
    opens the door."""
    if cmd.verb != "PUT":
        return False
    prso = cmd.prso
    assert prso is not None
    game.remove(prso)
    if prso == "GCARD":
        game.set_flag("CPOUT", True)
        game.tell(_string(game, "CONFISCATE"))
    elif game.bit(prso, "VICBIT") or game.bit(prso, "VILLAIN"):
        game.tell(game.pick_one("YUKS"))
    else:
        game.tell(f"{_string(game, 'GIGO')}{game.name(prso)} (now atomized) through the slot.")
    return True
