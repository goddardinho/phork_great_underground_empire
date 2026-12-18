from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.engine.registry import MissingAction
from phork.model import PLAYER
from tests.helpers import make_game


@pytest.fixture(autouse=True)
def plain_routines(monkeypatch: pytest.MonkeyPatch) -> None:
    """Routines that are not ported yet and are not what these tests are about."""
    for name in (
        "MAT-FUNCTION",
        "TREE",
        "CYCLOPS",
        "TROPHY-CASE",
        "WINDOW-FUNCTION",
        "BOTTLE-FUNCTION",
    ):
        monkeypatch.setitem(registry.OBJECT_ACTIONS, name, lambda game, cmd: False)
    for name in ("FOREST-ROOM", "CYCLOPS-ROOM", "TREE-ROOM"):
        monkeypatch.setitem(registry.ROOM_ACTIONS, name, lambda game, verb: False)


def at(room: str) -> Game:
    game = make_game()
    game.state.location = room
    game.set_flag("ALWAYS-LIT", True)
    return game


def give(game: Game, *object_ids: str) -> None:
    for object_id in object_ids:
        game.remove(object_id)
    game.state.contents[PLAYER] = [*game.state.contents.get(PLAYER, []), *object_ids]


def test_enter_walks_the_enter_exit() -> None:
    game = at("EHOUS")
    # the window door has no message, and this room has no walls to name
    assert game.execute("enter") == "You can't go that way."
    game.set_bit("WINDO", "OPENBIT")
    assert game.execute("enter").startswith("Kitchen\n")
    assert game.state.location == "KITCH"


def test_a_wall_where_there_is_no_exit() -> None:
    assert at("LROOM").execute("walk lamp") == "There is a wall there."
    assert at("WHOUS").execute("walk mailbox") == "You can't go that way."  # an outdoor room
    assert at("ATTIC").execute("go up") == "There is no way up."
    assert at("STUDI").execute("go down") == "There is no way down."


def test_climbing() -> None:
    game = at("FORE3")
    assert game.execute("climb tree").startswith("Up a Tree\n")
    assert game.state.location == "TREE"
    assert game.execute("climb up tree") == "You cannot climb any higher."
    game = at("ATTIC")
    give(game, "LAMP")
    assert game.execute("climb up lamp") == "Bizarre!"
    # "climb lamp" is CLIMB-FOO, which takes any object as a way up
    assert game.execute("climb lamp") == "You can't go that way."


def test_climbing_a_wall_is_of_no_avail(monkeypatch: pytest.MonkeyPatch) -> None:
    game = at("WHOUS")
    game.insert("GWALL", "R:WHOUS")
    monkeypatch.setitem(registry.OBJECT_ACTIONS, "GRANITE", lambda game, cmd: False)
    assert game.execute("climb up wall") == "Climbing the walls is of no avail."


def test_going_through_an_object() -> None:
    game = at("WHOUS")
    assert game.execute("go through mailbox").startswith("You hit your head against")
    give(game, "LAMP")
    assert game.execute("go through lamp") == "That would involve quite a contortion!"


def test_follow_and_stay() -> None:
    game = at("WHOUS")
    assert game.execute("follow") == "Ok."
    assert game.execute("stay") == "You will be lost without me."


def test_telling_someone() -> None:
    game = at("WHOUS")
    assert game.execute("tell mailbox") == "You cannot talk to that!"


def test_the_violin() -> None:
    game = at("WHOUS")
    give(game, "STRAD", "SWORD")
    assert game.execute("play violin") == "An amazingly offensive noise issues from the violin."
    assert game.execute("play violin with sword") == "Very good. The violin is now worthless."
    assert game.otval("STRAD") == 0
    assert game.int_prop("STRAD", "OTVAL") != 0  # the object itself is not changed


def test_send_and_blast() -> None:
    game = at("WHOUS")
    assert game.execute("send for mailbox") == "That doesn't make sends."
    assert game.execute("blast") == "I don't really know how to do that."


def test_chimney_needs_only_the_lamp_and_one_other_thing() -> None:
    game = at("STUDI")
    assert game.execute("up") == "Going up empty-handed is a bad idead."
    give(game, "LAMP", "SWORD", "STRAD")
    assert game.execute("up") == "The chimney is too narrow for you and all of your baggage."
    assert game.state.location == "STUDI"
    game.remove("STRAD")
    assert game.execute("up").startswith("Kitchen\n")
    assert game.state.location == "KITCH"


def test_the_trap_door_slams_again_after_the_chimney() -> None:
    game = at("STUDI")
    give(game, "LAMP")
    game.set_bit("DOOR", "TOUCHBIT")
    game.execute("up")
    assert not game.bit("DOOR", "TOUCHBIT")


def test_the_coffin_decides_whether_the_way_is_open() -> None:
    game = at("EGYPT")
    give(game, "COFFI")
    assert game.execute("east") == "The passage is too narrow to accomodate coffins."
    assert not game.flag("EGYPT-FLAG")
    game.remove("COFFI")
    # the crawlway has no room bits in the source, so GOTO refuses it as an excavation site
    assert game.execute("east").startswith("\t\tHalt! Excavation in Progress!")
    assert game.flag("EGYPT-FLAG")


def test_an_exit_action_that_is_not_ported_stops_loudly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(registry.EXIT_ACTIONS, "CHIMNEY-FUNCTION")
    game = at("STUDI")
    with pytest.raises(MissingAction, match="CHIMNEY-FUNCTION"):
        game.execute("up")
