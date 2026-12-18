from __future__ import annotations

from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import ScriptedRandom, make_game


def at(room: str, rolls: list[int] | None = None) -> Game:
    game = make_game()
    game.state.location = room
    game.set_flag("ALWAYS-LIT", True)
    if rolls is not None:
        game.rng = ScriptedRandom(rolls)
    return game


def test_the_spinning_carousel_sends_you_the_wrong_way() -> None:
    game = at("CAROU", [2])  # the third exit, east, is picked
    out = game.execute("north")
    assert out.startswith("Unfortunately, it is impossible to tell directions in here.\n")
    assert game.state.location == "MGRAI"


def test_leaving_the_carousel_by_exit_is_random_too() -> None:
    game = at("CAROU", [0])
    game.execute("exit")
    assert game.state.location == "CAVE4"


def test_a_carousel_that_has_stopped_obeys() -> None:
    game = at("CAROU")
    game.set_flag("CAROUSEL-FLIP", True)
    game.execute("west")
    assert game.state.location == "PASS1"
    assert game.execute("east") != ""  # no random roll needed on the way back either


def test_looking_around_the_carousel() -> None:
    game = at("CAROU")
    assert game.execute("look").splitlines()[1:3] == [
        "You are in a circular room with passages off in eight directions.",
        "Your compass needle spins wildly, and you can't get your bearings.",
    ]
    game.set_flag("CAROUSEL-FLIP", True)
    assert "compass needle" not in game.execute("look")


def test_the_magnet_room_exits() -> None:
    game = at("MAGNE")
    game.execute("east")
    assert game.state.location == "CMACH"
    game = at("MAGNE")
    game.execute("se")
    assert game.state.location == "ALICE"
    game = at("MAGNE")
    assert game.execute("north") == "There is a wall there."


def test_the_magnet_room_when_the_carousel_has_flipped() -> None:
    game = at("MAGNE", [10])
    game.set_flag("CAROUSEL-FLIP", True)
    assert game.execute("east").startswith("You cannot get your bearings...\n")
    assert game.state.location == "CMACH"
    game = at("MAGNE", [90])
    game.set_flag("CAROUSEL-FLIP", True)
    game.execute("east")
    assert game.state.location == "ALICE"


def test_the_magnet_kills_when_the_carousel_zooms() -> None:
    game = at("MAGNE")
    game.set_flag("CAROUSEL-FLIP", True)
    game.set_flag("CAROUSEL-ZOOM", True)
    game.state.location = "CMACH"
    game.state.location = "CAVE4"
    game.state.location = "MAGNE"
    game.apply_room_action("MAGNE", "GO-IN")
    assert game.state.deaths == 1


def test_the_slide() -> None:
    game = at("SLIDE")
    game.execute("down")
    assert game.state.location == "CELLA"

    game = at("SLIDE")
    game.state.timber_tie = "OTIMB"
    game.state.contents[PLAYER] = []
    out = game.execute("down")
    assert out.startswith("As you descend, you realize that the rope is slippery")
    assert game.state.location == "SLID1"
    assert game.state.clocks["SLDIN"].tick == 100 // 1 - 1
    game.state.clocks["SLDIN"].tick = 1
    out = game.execute("wait")
    assert "The rope slips from your grasp and you tumble to the cellar." in out
    assert game.state.location == "CELLA"


def test_things_left_on_the_slide_fall_to_the_cellar() -> None:
    game = at("SLID1")
    game.remove("LAMP")
    game.insert("LAMP", "R:SLID1")
    game.insert("MAT", "R:SLID1")
    out = game.execute("wait")
    assert "The lamp falls through the slide and is gone." in out
    assert game.holder_of("LAMP") == "R:CELLA"
    assert "The rubber mat" not in out  # the mat cannot be taken, so it only draws a remark


def test_the_slide_room_names_what_the_rope_is_tied_to() -> None:
    game = at("SLIDE")
    game.state.timber_tie = "OTIMB"
    assert "A broken timber is lying on the ground here.  Tied to it is a piece\n" in game.execute(
        "look"
    )
