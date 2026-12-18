from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.model import PLAYER
from tests.helpers import make_game


@pytest.fixture(autouse=True)
def plain_objects(monkeypatch: pytest.MonkeyPatch) -> None:
    """Routines that are not ported yet and have nothing to do with lists; "no special case"."""
    for name in ("MAT-FUNCTION", "DDOOR-FUNCTION", "BOTTLE-FUNCTION"):
        monkeypatch.setitem(registry.OBJECT_ACTIONS, name, lambda game, cmd: False)


def kitchen() -> Game:
    game = make_game()
    game.state.location = "KITCH"
    return game


def test_take_all_names_each_object_last_found_first() -> None:
    game = kitchen()
    out = game.execute("take all")
    # the room lists the sack, then the bottle; the source's list is built back to front
    assert out == "glass bottle:\n  Taken.\nbrown sack:\n  Taken."
    assert game.contents_of(PLAYER) == ["SBAG", "BOTTL"]


def test_take_all_skips_what_cannot_be_taken_and_says_when_nothing_is_left() -> None:
    game = make_game()
    assert game.execute("take all") == "welcome mat:\n  Taken."  # not the mailbox or the door
    assert game.execute("take all") == "I can't find anything."
    assert game.execute("drop all") == "welcome mat:\n  Dropped."
    assert game.execute("drop all") == "I couldn't find anything."
    assert game.execute("take treasures") == "I couldn't find any valuables."


def test_take_all_in_the_dark_and_the_wrong_verb() -> None:
    game = make_game()
    game.state.location = "ATTIC"
    assert game.execute("take all") == "It is too dark in here to see."
    game = kitchen()
    cmd = registry.VERBS["TAKE"]
    assert cmd is not None
    assert game.execute("look at all") == "Multiple inputs cannot be used with 'LKAT'."


def test_a_list_applies_the_verb_to_each_object_in_the_order_typed() -> None:
    game = kitchen()
    assert game.execute("take sack and bottle") == ("brown sack:\nTaken.\nglass bottle:\nTaken.")
    assert game.execute("drop sack and bottle") == "brown sack:\nDropped.\nglass bottle:\nDropped."
    assert game.execute("take the sack, the bottle") == "brown sack:\nTaken.\nglass bottle:\nTaken."


def test_all_but_leaves_out_what_was_named() -> None:
    game = kitchen()
    assert game.execute("take all but the sack") == "glass bottle:\n  Taken."
    assert game.holder_of("SBAG") == "R:KITCH"
    game.execute("drop all")
    assert game.execute("take all except bottle") == "brown sack:\n  Taken."


def test_valuables_and_possessions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(registry.OBJECT_ACTIONS, "CHALICE", lambda game, cmd: False)
    game = make_game()
    game.state.location = "LROOM"
    game.remove("CHALI")  # it starts elsewhere
    game.insert("CHALI", "R:LROOM")
    assert game.execute("take valuables") == "chalice:\n  Taken."
    game.execute("take lamp")
    assert game.execute("drop treasures") == "chalice:\n  Dropped."
    assert game.holder_of("CHALI") == "R:LROOM" and game.holder_of("LAMP") == PLAYER
    assert game.execute("drop possessions") == "lamp:\n  Dropped."


def test_put_all_tries_the_room_first_then_the_hands() -> None:
    game = make_game()
    game.execute("open mailbox")
    game.execute("take leaflet")
    game.remove("FDOOR")  # its routine is not ported; what is left is the mat and the mailbox
    assert game.execute("put all in mailbox") == (
        "leaflet:\n  Done.\nwelcome mat:\n  It won't fit.\nmailbox:\n  How can you do that?"
    )


def test_putting_something_in_itself_or_in_the_wrong_thing() -> None:
    game = make_game()
    game.execute("open mailbox")
    assert game.execute("put mailbox in mailbox") == "How can you do that?"
    game.execute("take mat")
    assert game.execute("put mat in leaflet") == "I can't do that."
    assert game.execute("put mat in mailbox") == "It won't fit."  # 12 does not fit in 10


def test_put_moves_the_object_and_reports_what_is_already_there() -> None:
    game = make_game()
    game.execute("open mailbox")
    assert game.execute("put leaflet in mailbox") == "The leaflet is already in the mailbox"
    game.execute("take leaflet")
    assert game.execute("put leaflet in mailbox") == "Done."
    assert game.holder_of("ADVER") == "O:MAILB"
    game.execute("close mailbox")
    assert game.execute("put mat in mailbox") == "I can't reach inside."


def test_put_takes_the_object_from_the_room_first_without_saying_so() -> None:
    game = make_game()
    game.execute("open mailbox")
    game.execute("take leaflet")
    game.execute("drop leaflet")
    assert game.execute("put leaflet in mailbox") == "Done."  # no "Taken."
    assert game.holder_of("ADVER") == "O:MAILB"


def test_put_takes_it_out_of_a_container_you_hold() -> None:
    game = make_game()
    game.execute("open mailbox")
    game.execute("take leaflet")
    game.remove("SBAG")
    game.state.contents[PLAYER] = ["SBAG"]
    game.insert("ADVER", "O:SBAG")
    game.set_bit("SBAG", "OPENBIT")
    assert game.execute("put leaflet in mailbox") == "Done."
    assert game.holder_of("ADVER") == "O:MAILB" and game.holder_of("SBAG") == PLAYER


def test_a_container_inside_the_thing_is_taken_out_first() -> None:
    game = make_game()
    game.state.location = "KITCH"
    game.set_bit("SBAG", "OPENBIT")
    game.remove("BOTTL")
    game.insert("BOTTL", "O:SBAG")
    game.set_bit("BOTTL", "OPENBIT")
    # the bottle is inside the sack: to put the sack in it, the bottle comes out first
    assert game.execute("put sack in bottle") == "Taken.\nIt won't fit."
    assert game.holder_of("BOTTL") == PLAYER


def test_dropping_inside_a_vehicle_puts_it_into_the_vehicle(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(registry.OBJECT_ACTIONS, "RBOAT-FUNCTION", lambda game, cmd: False)
    game = make_game()
    game.state.location = "LROOM"
    game.insert("RBOAT", "R:LROOM")
    game.execute("take lamp")
    game.execute("board boat")
    assert game.execute("drop lamp") == "Done."
    assert game.holder_of("LAMP") == "O:RBOAT"


def test_count() -> None:
    game = make_game()
    assert game.execute("count possessions") == "You have no possessions."
    game.execute("open mailbox")
    game.execute("take leaflet")
    assert game.execute("count possessions") == "You have 1 possession."
    assert game.execute("count valuables") == "You have no valuables."
    game.state.location = "LROOM"
    assert game.execute("count valuables") == (
        "You have no valuables.\nYour adventure has netted no treasures."
    )
    assert game.execute("count leaflet") == "You have lost your mind."


def test_count_the_special_objects() -> None:
    game = make_game()
    game.state.location = "LROOM"
    assert game.state.omatch["MATCH"] == 5
    game.remove("MATCH")
    game.state.contents[PLAYER] = ["MATCH"]
    assert game.execute("count match") == "You have 4 matches."
    game.state.omatch["MATCH"] = 2
    assert game.execute("count match") == "You have 1 match."
