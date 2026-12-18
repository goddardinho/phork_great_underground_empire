from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.engine.registry import MissingAction
from phork.model import PLAYER
from tests.helpers import make_game


@pytest.fixture(autouse=True)
def vehicle_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    """The vehicles' own action routines are not ported; these stand in for "no special case"."""
    for name in ("BARREL", "RBOAT-FUNCTION"):
        monkeypatch.setitem(registry.OBJECT_ACTIONS, name, lambda game, cmd: False)


def with_boat() -> Game:
    game = make_game()
    game.state.location = "LROOM"
    game.insert("RBOAT", "R:LROOM")
    return game


def test_boarding_puts_the_player_in_the_vehicle() -> None:
    game = with_boat()
    assert game.execute("board boat") == "You are now in the magic boat."
    assert game.state.vehicle == "RBOAT" and game.contents_of("O:RBOAT")[0] == "#####"
    assert game.execute("board boat") == "You are already in the magic boat, cretin!"
    assert game.execute("take boat") == "You are in it, loser!"
    assert game.execute("take in boat") == "You are already in the magic boat, cretin!"


def test_the_room_description_names_the_vehicle_and_marks_what_is_outside() -> None:
    game = with_boat()
    game.execute("board boat")
    out = game.execute("look")
    lines = out.splitlines()
    assert "You are in the magic boat." in lines
    assert any(line.endswith(" [in the room]") for line in lines)
    assert not any(line == "There is a magic boat here." for line in lines)  # not listed twice


def test_things_that_are_not_vehicles_and_vehicles_out_of_reach() -> None:
    game = with_boat()
    assert game.execute("board mat") == "I can't see any mat here."
    game.state.location = "WHOUS"
    assert game.execute("board mailbox") == "I suppose you have a theory on boarding a mailbox."
    game.insert("BARRE", "O:MAILB")
    game.set_bit("MAILB", "OPENBIT")
    assert game.execute("board barrel") == "The wooden barrel must be on the ground to be boarded."


def test_disembarking_and_dropping_the_vehicle() -> None:
    game = with_boat()
    game.execute("board boat")
    assert game.execute("disembark boat") == "You are on your own feet again."
    assert game.state.vehicle is None and "#####" not in game.contents_of("O:RBOAT")
    assert game.execute("disembark boat") == "You aren't in that!"
    game.execute("board boat")
    # "drop boat" never gets that far (DROP wants the object in hand); the routine itself does
    assert game.perform_verb("DROP", "RBOAT")
    assert game.flush() == "You are on your own feet again.\n" and game.state.vehicle is None


def test_cannot_disembark_where_it_would_be_fatal() -> None:
    game = with_boat()
    game.execute("board boat")
    game.state.location = "RIVR1"
    game.set_flag("ALWAYS-LIT", True)
    game.remove("RBOAT")
    game.insert("RBOAT", "R:RIVR1")
    assert game.execute("disembark boat") == (
        "You realize, just in time, that disembarking here would probably be\nfatal."
    )
    assert game.state.vehicle == "RBOAT"


def test_the_vehicle_goes_where_the_player_goes() -> None:
    game = with_boat()
    game.execute("board boat")
    assert game.goto("RIVR1")  # a boat suits water
    assert game.state.location == "RIVR1" and game.holder_of("RBOAT") == "R:RIVR1"
    assert game.goto("LROOM")  # and land
    assert game.holder_of("RBOAT") == "R:LROOM"


def test_the_wrong_vehicle_or_none_cannot_go_there() -> None:
    game = make_game()
    assert not game.goto("RIVR1")
    assert game.flush() == "You can't go there without a vehicle.\n"
    game.state.vehicle = "BARRE"  # a barrel has no type, so it suits neither water nor air
    assert not game.goto("RIVR1")
    assert game.flush() == "You can't go there in a wooden barrel.\n"
    assert game.state.location == "WHOUS"


def test_dropping_something_inside_a_vehicle_needs_the_unported_putter() -> None:
    game = with_boat()
    game.execute("take lamp")
    game.execute("board boat")
    with pytest.raises(MissingAction, match="PUTTER"):
        game.execute("drop lamp")


def test_dying_leaves_the_vehicle() -> None:
    game = with_boat()
    game.execute("board boat")
    from phork.engine.death import jigs_up

    jigs_up(game, "Oh, no!")
    assert game.state.vehicle is None and PLAYER in game.state.contents
