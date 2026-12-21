from __future__ import annotations

from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import make_game


def at(room: str, *carried: str) -> Game:
    game = make_game()
    game.state.location = room
    game.state.thief_active = False
    game.set_flag("ALWAYS-LIT", True)
    for object_id in carried:
        game.remove(object_id)
    game.state.contents[PLAYER] = list(carried)
    return game


def test_the_icing_can_only_be_read_through_the_flask() -> None:
    game = at("ALICE", "FLASK", "BOTTL", "RDICE", "ORICE", "BLICE")
    assert game.execute("read red cake").startswith("The only writing legible is a capital E.")
    assert game.execute("read red cake with bottle") == (
        "The letters appear larger, but still are too small to be read."
    )
    assert game.execute("read red cake with flask") == "The icing, now visible, says 'Evaporate'."
    assert game.execute("read orange cake with flask") == "The icing, now visible, says 'Explode'."
    assert game.execute("read blue cake with flask") == "The icing, now visible, says 'Enlarge'."


def test_the_eat_me_cake_enlarges_the_room_and_what_lies_in_it() -> None:
    game = at("ALICE", "BLICE")
    sizes = {o: game.int_prop(o, "OSIZE") for o in ("ATABL", "ORICE", "RDICE")}
    out = game.execute("eat eat-me cake")
    assert "Suddenly, the room appears to have become very large." in out
    assert game.state.location == "ALISM"
    assert game.holder_of("ECAKE") is None
    for object_id, size in sizes.items():
        assert game.holder_of(object_id) == "R:ALISM"
        assert game.int_prop(object_id, "OSIZE") == size * 64
    assert game.holder_of("BLICE") == PLAYER
    assert game.contents_of("R:ALICE") == []
    assert "Your load is too heavy" in game.execute("take red cake")


def test_the_blue_cake_restores_the_room() -> None:
    game = at("ALICE", "BLICE")
    game.execute("eat eat-me cake")
    out = game.execute("eat blue cake")
    assert out.startswith("The room around you seems to be getting smaller.")
    assert game.state.location == "ALICE"
    assert game.holder_of("ORICE") == "R:ALICE"
    assert game.int_prop("ORICE", "OSIZE") == 4
    assert game.int_prop("ATABL", "OSIZE") == game.world.objects["ATABL"].props.get("OSIZE", 5)


def test_the_robot_vanishes_from_the_big_room_and_comes_back() -> None:
    game = at("ALICE", "BLICE")
    game.remove("ROBOT")
    game.insert("ROBOT", "R:ALICE")
    game.execute("eat eat-me cake")
    assert not game.bit("ROBOT", "OVISON")
    game.execute("eat blue cake")
    assert game.bit("ROBOT", "OVISON")


def test_the_blue_cake_in_the_wrong_room_crushes_you() -> None:
    game = at("ALITR", "BLICE")
    out = game.execute("eat blue cake")
    assert "The room around you seems to be getting smaller." in out
    assert "somewhat\ndemolished." in out
    assert game.state.deaths == 1


def test_the_orange_cake_blasts_the_room_when_eaten_or_thrown() -> None:
    for command in ("eat orange cake", "throw orange cake at table"):
        game = at("ALICE", "ORICE")
        out = game.execute(command)
        assert "You have been blasted to smithereens (wherever they are)." in out
        assert game.state.deaths == 1
        assert game.room_bit("ALICE", "RMUNGBIT")
        assert game.state.room_desc["ALICE"].startswith("The door to the room seems to be blocked")


def test_the_orange_cake_is_harmless_away_from_the_tea_room() -> None:
    game = at("LROOM", "ORICE")
    assert "hit the spot" in game.execute("eat orange cake")
    assert game.state.deaths == 0


def test_the_red_cake_evaporates_the_pool() -> None:
    game = at("ALITR", "RDICE")
    assert not game.bit("SAFFR", "OVISON")
    out = game.execute("throw red cake at pool")
    assert out.startswith("The pool of water evaporates, revealing a tin of rare spices.")
    assert game.holder_of("POOL") is None
    assert game.bit("SAFFR", "OVISON")


def test_the_sizes_survive_a_save() -> None:
    game = at("ALICE")
    game.execute("eat eat-me cake")
    restored = type(game.state).from_dict(game.state.to_dict())
    assert restored.osize == game.state.osize
