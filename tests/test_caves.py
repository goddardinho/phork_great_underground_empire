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
    # no random roll is needed on the way back either
    assert (
        game.execute("east")
        == "Round room\nYou are in a circular room with passages off in eight directions."
    )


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


def test_the_rope_ties_to_the_railing_and_hangs_in_the_dome() -> None:
    game = at("DOME")
    game.remove("ROPE")
    game.state.contents[PLAYER] = ["ROPE"]
    assert game.execute("tie rope to railing") == (
        "The rope drops over the side and comes within ten feet of the floor."
    )
    assert game.flag("DOME-FLAG") and game.holder_of("ROPE") == "R:DOME"
    assert game.bit("ROPE", "CLIMBBIT")
    assert game.execute("tie rope to railing") == "The rope is already attached."
    assert game.execute("take rope") == "The rope is tied to the railing."
    assert "Hanging down from the railing is a rope which ends about ten feet" in game.execute(
        "look"
    )
    assert game.execute("untie rope") == "The rope is now untied."
    assert not game.flag("DOME-FLAG") and not game.bit("ROPE", "CLIMBBIT")
    assert game.execute("untie rope") == "It is not tied to anything."


def test_a_rope_dropped_in_the_dome_falls_to_the_torch_room() -> None:
    game = at("DOME")
    game.remove("ROPE")
    game.state.contents[PLAYER] = ["ROPE"]
    assert game.execute("drop rope") == "The rope drops gently to the floor below."
    assert game.holder_of("ROPE") == "R:MTORC"


def test_the_leap_from_the_dome_is_fatal() -> None:
    game = at("DOME")
    game.apply_room_action("DOME", "JUMP")
    assert game.flush().startswith("I'm afraid that the leap you attempted has done you in.")
    assert game.state.deaths == 1


def test_the_rope_ties_to_a_timber_in_the_room_only() -> None:
    game = at("TIMBE")
    game.remove("ROPE")
    game.state.contents[PLAYER] = ["ROPE"]
    assert (
        game.execute("tie rope to timber")
        == ("The rope is fastened to a broken timber.\n")[:-1] + ""
    )
    assert game.state.timber_tie == "OTIMB" and game.holder_of("ROPE") == "R:TIMBE"
    assert game.execute("tie rope to timber") == "The rope is already attached."
    assert game.execute("take rope") == "The rope is tied to a broken timber."
    out = game.execute("take timber")
    assert out.startswith(
        "The rope comes loose as you take the broken timber.\nThe rope is now untied."
    )
    assert game.state.timber_tie is None
    assert game.world.strings["TIMBER-UNTIED"] == game.prop("OTIMB", "ODESC1")


def test_tying_the_rope_to_something_else() -> None:
    game = at("TIMBE")
    game.remove("ROPE")
    game.state.contents[PLAYER] = ["ROPE", "LAMP"]
    assert game.execute("tie rope to lamp") == "There is nothing it can be tied to."
    game.state.contents[PLAYER] = ["OTIMB", "ROPE"]
    game.remove("OTIMB")
    game.state.contents[PLAYER] = ["OTIMB", "ROPE"]
    assert game.execute("tie rope to timber") == "It is too clumsy when you are carrying it."


def test_untying_from_what_it_is_tied_to() -> None:
    game = at("DOME")
    game.remove("ROPE")
    game.insert("ROPE", "R:DOME")
    assert game.execute("untie rope from railing") == "It's not attached to that!"
    game.remove("ROPE")
    game.state.contents[PLAYER] = ["ROPE"]
    game.execute("tie rope to railing")
    assert game.execute("untie rope from railing") == "The rope is now untied."


def test_the_slide_rope() -> None:
    game = at("WHOUS")
    game.insert("SROPE", "R:WHOUS")
    game.perform_verb("TAKE", "SROPE")
    assert game.flush() == "What do you think is suspending you in midair?\n"
    game.perform_verb("EXAMI", "SROPE")
    assert game.flush() == "It's not easy to play with the rope in your position.\n"


def test_the_shaft_pays_once_for_a_light() -> None:
    game = at("BSHAF")
    before = game.state.score
    game.apply_room_action("BSHAF", "GO-IN")
    assert game.state.score == before + 10 and game.flag("EMPTY-HANDED")
    game.apply_room_action("BSHAF", "GO-IN")
    assert game.state.score == before + 10
