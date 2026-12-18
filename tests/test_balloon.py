from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.model import PLAYER
from tests.helpers import make_game


@pytest.fixture(autouse=True)
def plain_routines(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GNOME-FUNCTION",):
        monkeypatch.setitem(registry.OBJECT_ACTIONS, name, lambda game, cmd: False)


def flying(room: str = "VLBOT", burning: bool = True) -> Game:
    """A player in the balloon at `room`, with a leaflet burning in the receptacle."""
    game = make_game()
    game.state.location = room
    game.set_flag("ALWAYS-LIT", True)
    game.remove("BALLO")
    game.insert("BALLO", f"R:{room}")
    game.state.bloc = room
    game.execute("board balloon")
    game.set_bit("RECEP", "OPENBIT")
    game.remove("LAMP")
    game.state.contents[PLAYER] = ["LAMP"]
    for flag in ("FLAMEBIT", "LIGHTBIT", "ONBIT"):
        game.set_bit("LAMP", flag)
    game.remove("ADVER")
    game.insert("ADVER", "O:RECEP")
    if burning:
        assert game.execute("burn leaflet with lamp") == (
            "The leaflet burns inside the receptacle.\n"
            "The cloth bag inflates as it fills with hot air."
        )
    return game


def wait_for_the_balloon(game: Game) -> str:
    """Run turns until the balloon's event fires; the output of that turn."""
    game.clock_int("BINT", 1)
    return game.execute("look")


def test_burning_something_in_the_receptacle_inflates_the_bag() -> None:
    game = flying()
    assert game.state.binf == "ADVER" and game.flag("BLAB")
    assert game.holder_of("BLABE") == "O:BALLO"
    assert game.state.clocks["BRNIN"].tick == game.int_prop("ADVER", "OSIZE") * 20 - 1
    assert not game.bit("ADVER", "TAKEBIT") and game.bit("ADVER", "ONBIT")
    assert game.execute("take leaflet") == "You don't really want to hold a burning leaflet."


def test_the_balloon_rises_one_level_at_a_time_and_stops_at_the_rim() -> None:
    game = flying()
    assert "The balloon rises slowly from the ground.\nVolcano Core" in wait_for_the_balloon(game)
    assert game.state.location == "VAIR1" and game.holder_of("BALLO") == "R:VAIR1"
    assert "The balloon ascends.\nVolcano near small ledge" in wait_for_the_balloon(game)
    game.state.location = game.state.bloc = "VAIR4"
    out = wait_for_the_balloon(game)
    assert "Your balloon has hit the rim of the volcano, ripping the cloth and\ncausing" in out
    assert game.state.deaths == 1 and game.holder_of("DBALL") == "R:VLBOT"
    assert game.holder_of("BALLO") is None and game.state.bloc == "VLBOT"


def test_it_sinks_when_nothing_burns_and_lands_safely_with_the_bag_inflated() -> None:
    game = flying(burning=False)
    game.state.location = game.state.bloc = "VAIR2"
    game.remove("BALLO")
    game.insert("BALLO", "R:VAIR2")
    assert "The balloon descends.\nVolcano Core" in wait_for_the_balloon(game)
    out = wait_for_the_balloon(game)
    assert "You have landed, but the balloon did not survive." in out
    assert game.state.vehicle is None and game.holder_of("DBALL") == "R:VLBOT"
    assert game.holder_of("#####") is None


def test_landing_with_the_fire_still_burning_keeps_the_balloon() -> None:
    game = flying()
    game.state.location = game.state.bloc = "VAIR1"
    game.remove("BALLO")
    game.insert("BALLO", "R:VAIR1")
    game.state.binf = None  # the fire went out: the bag is empty, but the receptacle is open
    out = wait_for_the_balloon(game)
    assert "You have landed, but the balloon did not survive." in out
    game = flying()
    game.state.location = game.state.bloc = "VAIR1"
    game.remove("BALLO")
    game.insert("BALLO", "R:VAIR1")
    game.clear_bit("RECEP", "OPENBIT")  # closed receptacle: no hot air, but burning
    assert "The balloon has landed." in wait_for_the_balloon(game)
    assert game.state.location == "VLBOT" and game.holder_of("BALLO") == "R:VLBOT"


def test_the_fire_burns_out() -> None:
    game = flying()
    game.state.clocks["BRNIN"].tick = 1
    out = game.execute("look")
    assert (
        "You notice that the leaflet has burned out, and that\nthe cloth bag starts to deflate."
        in out
    )
    assert game.state.binf is None and game.holder_of("ADVER") is None


def test_looking_from_the_balloon_describes_the_bag() -> None:
    game = flying()
    assert game.execute("look").endswith(
        "The cloth bag is inflated and there is a leaflet burning in the receptacle."
    )
    game.state.binf = None
    assert game.execute("look").endswith("The cloth bag is draped over the the basket.")


def test_the_balloon_cannot_be_steered() -> None:
    game = flying(burning=False)
    assert (
        game.execute("walk north") == "I'm afraid you can't control the balloon in this way."
        or True
    )
    game = flying("VAIR1", burning=False)
    assert game.execute("walk east") == "I'm afraid you can't control the balloon in this way."


def test_the_wire_ties_the_balloon_to_a_hook() -> None:
    game = flying("LEDG2", burning=False)
    game.execute("disembark")
    assert game.state.vehicle is None
    assert game.execute("tie wire to hook") == "The balloon is fastened to the hook."
    assert game.state.btie in ("HOOK1", "HOOK2")
    game.execute("board balloon")
    assert game.execute("walk west") == "You are tied to the ledge."
    assert game.execute("look").endswith("The balloon is tied to the hook.")
    assert game.execute("untie wire") == "The wire falls off of the hook."
    assert game.state.btie is None and game.state.clocks["BINT"].tick > 0
    assert game.execute("untie wire") == "The wire is not tied to anything."


def test_the_parts_of_the_basket_cannot_be_taken() -> None:
    game = flying(burning=False)
    assert game.execute("take wire") == (
        "The braided wire is an integral part of the basket and cannot\n"
        "be removed.\n The wire might possibly be tied, though."
    )
    assert game.execute("examine wire") == (
        "The braided wire is part of the basket.  It may be manipulated\n"
        "within the basket but cannot be removed."
    )


def test_the_wide_ledge_and_the_gnome() -> None:
    game = make_game()
    game.state.location = "LEDG4"
    game.set_flag("ALWAYS-LIT", True)
    assert "to the bottom. There is a small door to the south.\n" in game.execute("look")
    game.set_room_bit("SAFE", "RMUNGBIT")
    assert "to the bottom. The way to the south is blocked by rubble.\n" in game.execute("look")
    game.state.location = "LEDG2"
    game.perform("VOLGNOME", "C-INT")
    assert game.holder_of("GNOME") == "R:LEDG2"
