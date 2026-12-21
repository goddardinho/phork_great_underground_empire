from __future__ import annotations

from phork.engine import Game
from phork.engine.death import jigs_up
from phork.model import CP_GRID, PLAYER, State
from tests.helpers import MDL_DIR, make_game, needs_source

# The shortest way to the gold card, and then from the card to the ladder at the entrance
TO_THE_CARD = ["push south wall", "east", "se", "east", "push south wall"]
TO_THE_LADDER = (
    "north,north,north,push east wall,sw,sw,nw,nw,push east wall,south,se,se,push south wall,"
    "east,ne,north,north,push west wall,nw,push south wall,push south wall,push south wall,"
    "push east wall,south,south,push west wall,push north wall,ne,push west wall,"
    "push west wall,se,push west wall,push west wall,push north wall,push north wall,"
    "push north wall,nw"
).split(",")


def inside(cell: int = 10) -> Game:
    game = make_game()
    game.state.thief_active = False
    game.state.location = "CPANT"
    game.execute("down")
    if cell != 10:
        game.state.cp_here = cell
        game.state.contents["R:CP"] = game.state.cp_objs.pop(cell, [])
    return game


def play(game: Game, commands: list[str]) -> None:
    for command in commands:
        out = game.execute(command)
        assert "There is a wall there." not in out and "does not budge" not in out, command


def test_the_first_room_is_described_in_words() -> None:
    game = make_game()
    game.state.location = "CPANT"
    out = game.execute("down")
    assert out == (
        "Room in a Puzzle\n"
        "You are in a small square room bounded to the north and west with\n"
        "marble walls and to the east and south with sandstone walls."
    )
    assert game.state.cp_here == 10
    game.set_bit("WARNI", "TOUCHBIT")
    assert game.execute("look").endswith("It\nappears the thief was correct.")


def test_walls_are_met_pushed_and_followed_by_diagrams() -> None:
    game = inside()
    assert game.execute("north") == "There is a wall there."
    assert game.execute("push north wall") == "The wall does not budge."
    assert game.execute("push west wall") == "The wall does not budge."
    game.state.cp_grid[10] = 0
    assert game.execute("push east wall") == "There is only a passage in that direction."
    game.state.cp_grid[10] = -1
    out = game.execute("push east wall")
    assert out.startswith("The wall slides forward and you follow it\n....\nThe architecture")
    assert out.endswith(
        "Room in a Puzzle\n      |MM MM ??|\nWest  |   .. SS|  East\n      |SS    MM|"
    )
    assert game.state.cp_here == 11
    out = game.execute("push east wall")
    assert out.startswith("The wall slides forward and you follow it\n to this position:\n")
    assert "architecture" not in out
    assert game.execute("look").endswith("|  East\n      |   MM ??|")


def test_diagonals_need_a_free_cell_beside_them() -> None:
    game = inside()
    assert game.execute("se") == "There is a wall there."
    game.state.cp_grid[10] = 0  # the cell east of the entrance
    assert "Room in a Puzzle" in game.execute("se")
    assert game.state.cp_here == 19


def test_solving_the_puzzle_with_the_card() -> None:
    game = inside()
    play(game, TO_THE_CARD)
    assert game.state.cp_here == 37
    out = game.execute("look")
    assert "The center of the floor here is noticeably depressed." in out
    assert "Nestled inside the niche is an engraved gold card." in out
    assert game.execute("take card") == "Taken."
    play(game, TO_THE_LADDER)
    assert game.state.cp_here == 10
    assert "There is a ladder here, firmly attached to the east wall." in game.execute("look")
    out = game.execute("climb ladder")
    assert out.startswith("Small Square Room\n")
    assert game.state.location == "CPANT" and game.flag("CPSOLVE")
    assert game.holder_of("GCARD") == PLAYER


def test_the_way_up_needs_the_ladder_in_the_right_place() -> None:
    game = inside()
    assert game.execute("up") == "The exit is too far above your head."
    game.state.cp_grid[10] = -2
    assert game.execute("up") == "With the help of the ladder, you exit the puzzle."
    assert game.state.location == "CPANT"
    game = inside()
    game.state.cp_grid[10] = 0
    game.execute("east")
    assert game.execute("up") == "There is no way up."


def test_the_ladders() -> None:
    game = inside()
    assert game.execute("climb ladder") == "I can't see any ladder here."
    game.state.cp_grid[10] = -2
    assert game.execute("examine ladder") == "Come, come!"
    game.state.cp_grid[10] = 0
    game.state.cp_grid[8] = -3
    assert (
        game.execute("climb ladder") == "You hit your head on the ceiling and fall off the ladder."
    )
    game.set_flag("CPPUSH", True)
    assert "firmly attached to the west wall" in game.execute("look")


def test_a_wall_pushed_over_the_hole_blocks_it() -> None:
    game = inside(12)
    game.state.cp_grid[9] = 0
    assert game.execute("push west wall").startswith("The wall slides forward")
    assert game.flag("CPBLOCK") and game.state.cp_here == 11
    game.state.location = "CPANT"
    assert game.execute("down") == "The way is blocked by sandstone.\nThere is no way down."


def test_what_you_drop_stays_in_its_cell() -> None:
    game = inside()
    game.remove("LAMP")
    game.insert("LAMP", PLAYER)
    assert game.execute("drop lamp") == "Dropped."
    assert game.holder_of("LAMP") == "R:CP"
    play(game, TO_THE_CARD[:1])
    assert game.holder_of("LAMP") is None and "LAMP" in game.state.cp_objs[10]
    game.execute("north")
    assert game.state.cp_here == 10
    assert game.holder_of("LAMP") == "R:CP"


def test_the_lamp_left_in_the_puzzle_goes_with_you_when_you_die() -> None:
    game = inside()
    game.remove("LAMP")
    game.state.cp_objs[37].append("LAMP")
    jigs_up(game, "You die.")
    assert game.state.deaths == 1
    assert game.holder_of("LAMP") == "R:LROOM"  # the first thing a dead player carried
    assert all("LAMP" not in ids for ids in game.state.cp_objs.values())
    game = inside()
    game.remove("LAMP")
    game.insert("LAMP", "R:CP")
    jigs_up(game, "You die.")
    assert game.holder_of("LAMP") == "R:LROOM"  # the first thing a dead player carried


def test_the_slit_and_the_steel_door() -> None:
    game = inside(52)
    game.set_flag("CPPUSH", True)
    assert "The west wall here has a large steel door at its center.  On one\nside" in (
        game.execute("look")
    )
    assert game.execute("west") == "The metal door bars the way."
    game.remove("STICK")
    game.insert("STICK", PLAYER)
    out = game.execute("put stick in slit")
    assert out.startswith("The item vanishes into the slot.")
    assert out.endswith(f"the {game.name('STICK')} (now atomized) through the slot.")
    assert game.holder_of("STICK") is None
    game.insert("GCARD", PLAYER)
    out = game.execute("put card in slit")
    assert out.startswith("The card slides easily into the slot and vanishes and the metal door\n")
    assert game.flag("CPOUT")
    assert "large opening at its center" in game.execute("look")
    game.set_flag("ALWAYS-LIT", True)
    out = game.execute("west")
    assert out.startswith("Side Room\nYou are in a room with an exit to the north and a passage")
    assert game.state.location == "CPOUT"
    out = game.execute("east")
    assert out.startswith("Room in a Puzzle\n") and game.state.cp_here == 52


def test_the_side_room_before_the_door_is_open() -> None:
    game = make_game()
    game.state.thief_active = False
    game.state.location = "CPOUT"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute("look").endswith("an exit to the north and a metal door to the east.")
    assert game.execute("east") == "The steel door bars the way."


def test_the_puzzle_survives_a_save() -> None:
    game = inside()
    play(game, TO_THE_CARD)
    restored = State.from_dict(game.state.to_dict())
    assert restored.cp_here == 37
    assert restored.cp_grid == game.state.cp_grid
    assert restored.cp_objs == game.state.cp_objs
    assert isinstance(next(iter(restored.cp_objs)), int)


@needs_source
def test_the_grid_is_the_sources() -> None:
    text = (MDL_DIR / "dung.mud").read_text(encoding="latin-1")
    block = text.split("<SETG CPUVEC", 1)[1].split(";", 1)[0]
    numbers = [
        int(word) for word in block.replace(">", " ").split()[1:] if word.lstrip("-").isdigit()
    ]
    assert tuple(numbers) == CP_GRID
