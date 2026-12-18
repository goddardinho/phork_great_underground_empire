from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.model import PLAYER
from tests.helpers import FixedRandom, make_game


@pytest.fixture(autouse=True)
def plain_routines(monkeypatch: pytest.MonkeyPatch) -> None:
    """Routines of objects that are not ported yet and are not what these tests are about."""
    for name in ("PDOOR-FUNCTION", "SWORD"):
        monkeypatch.setitem(registry.OBJECT_ACTIONS, name, lambda game, cmd: False)


def at(room: str) -> Game:
    game = make_game()
    game.state.location = room
    game.set_flag("ALWAYS-LIT", True)
    return game


def give(game: Game, *object_ids: str) -> None:
    for object_id in object_ids:
        game.remove(object_id)
    game.state.contents[PLAYER] = [*game.state.contents.get(PLAYER, []), *object_ids]


def test_the_mat_can_be_taken_and_what_lies_on_it_falls() -> None:
    game = at("WHOUS")
    assert game.execute("take mat") == "Taken."
    game = at("WHOUS")
    game.state.matobj = "PKEY"
    out = game.execute("move mat")
    assert out.startswith("As the mat is moved, a rusty iron key falls from it and onto the floor.")
    assert game.state.matobj is None and game.holder_of("PKEY") == "R:WHOUS"


def test_putting_the_mat_under_a_door() -> None:
    game = at("CLEAR")
    give(game, "MAT", "LAMP")
    assert game.execute("put mat under lamp") == "You can't do that."
    game.insert("PDOOR", "R:CLEAR")
    assert game.execute("put mat under door") == "The mat fits easily under the door."
    assert game.flag("MUD") and game.holder_of("MAT") == "R:CLEAR"
    assert game.execute("put lamp under door") == "There's not enough room under this door."


def test_the_pile_of_leaves_hides_a_grating() -> None:
    game = at("CLEAR")
    assert game.execute("look under leaves") == "Underneath the pile of leaves is a grating."
    assert game.execute("move leaves") == "Done.\nA grating appears on the ground."
    assert game.bit("GRATE", "OVISON") and game.flag("GRATE-REVEALED")
    give(game, "LAMP")
    assert game.execute("burn leaves with lamp") == "With a lamp??!?"


def test_burning_the_leaves() -> None:
    game = at("CLEAR")
    give(game, "LAMP")
    for flag in ("FLAMEBIT", "LIGHTBIT", "ONBIT"):
        game.set_bit("LAMP", flag)
    out = game.execute("burn leaves with lamp")
    assert out == (
        "A grating appears on the ground.\nThe leaves burn and the neighbors start to complain."
    )
    game = at("CLEAR")
    give(game, "LAMP", "LEAVE")
    for flag in ("FLAMEBIT", "LIGHTBIT", "ONBIT"):
        game.set_bit("LAMP", flag)
    assert "so offends\nthe neighbors" in game.execute("burn leaves with lamp")
    assert game.state.deaths == 1


def test_the_clearing_and_the_maze_room_describe_the_grating() -> None:
    game = at("CLEAR")
    assert game.execute("look").splitlines()[1:3] == [
        "You are in a clearing, with a forest surrounding you on the west",
        "and south.",
    ]
    game.set_flag("GRATE-REVEALED", True)
    assert "\nThere is a grating securely fastened into the ground.\n" in game.execute("look")
    game.set_bit("GRATE", "OPENBIT")
    assert "\nThere is an open grating, descending into darkness.\n" in game.execute("look")
    game = at("MGRAT")
    assert game.execute("look").endswith(
        "Above you is a grating locked with a skull-and-crossbones lock."
    )


def test_the_house_seen_from_outside() -> None:
    game = at("CLEAR")
    assert game.execute("examine house") == "You're not at the house."
    assert game.execute("find house") == "It seems to be to the southwest."
    game = at("EHOUS")
    assert game.execute("find house") == "It's right in front of you.  Are you blind or something?"
    assert game.execute("burn house with lamp") == "I can't see any lamp here."
    assert game.execute("go through house") == "The window is closed."
    game.set_bit("WINDO", "OPENBIT")
    assert game.execute("go through house").startswith("Kitchen\n")


def test_the_forest_chirps_now_and_then() -> None:
    game = at("FORE1")
    game.execute("look")
    game.apply_room_action("FORE1", "GO-IN")
    assert game.state.clocks["FORIN"].tick == -1 and game.state.clocks["FORIN"].enabled
    game.rng = FixedRandom(0)
    assert "chirping of a song bird" in game.execute("wait")
    game.state.location = "WHOUS"
    game.execute("look")
    assert not game.state.clocks["FORIN"].enabled


def test_the_tree_and_what_falls_from_it() -> None:
    game = at("TREE")
    give(game, "LAMP")
    out = game.execute("drop lamp")
    assert "The lamp falls to the ground." in out and game.holder_of("LAMP") == "R:FORE3"
    give(game, "EGG")
    out = game.execute("drop egg")
    assert "The egg falls to the ground, and is seriously damaged." in out
    assert game.holder_of("BEGG") == "R:FORE3" and game.otval("BEGG") == 2
    assert game.otval("BCANA") == 1
    out = game.execute("look")
    assert "On the ground below you can see:  a broken jewel-encrusted egg, and a lamp." in out


def test_the_songbird() -> None:
    game = at("FORE1")
    game.insert("BIRD", "R:FORE1")
    assert game.execute("examine bird") == "I can't see any songbird here."
    assert game.execute("find bird") == "The songbird is not here, but is probably nearby."


def test_digging_on_the_beach() -> None:
    game = at("BEACH")
    give(game, "SHOVE")
    assert game.execute("dig sand with shovel") == "You seem to be digging a hole here."
    game.execute("dig sand with shovel")
    game.execute("dig sand with shovel")
    assert game.execute("dig sand with shovel") == "You can see a small statue here in the sand."
    assert game.bit("STATU", "OVISON")
    out = game.execute("dig sand with shovel")
    assert out.startswith("The hole collapses, smothering you.")
    assert game.state.counters["BEACH-DIG"] == 0 and game.state.deaths == 1


def test_digging_the_ground_and_the_guano(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(registry.ROOM_ACTIONS, "BATS-ROOM", lambda game, verb: False)
    game = at("WHOUS")
    give(game, "SHOVE")
    game.insert("GROUN", "R:WHOUS")
    assert game.execute("dig ground with shovel") == "The ground is too hard for digging here."
    game = at("BATS")
    give(game, "SHOVE")
    game.insert("GUANO", "R:BATS")
    assert game.execute("dig guano with shovel") == "You are digging into a pile of bat guano."
    for _ in range(2):
        game.execute("dig guano with shovel")
    assert game.execute("dig guano with shovel") == "This is getting you nowhere."


def test_opening_the_egg() -> None:
    game = at("WHOUS")
    give(game, "EGG", "LAMP", "SWORD")
    assert game.execute("open egg with lamp") == (
        "The concept of using a lamp is certainly original."
    )
    assert (
        game.execute("open egg with lamp") == "Not to say that using the lamp isn't original too..."
    )
    assert game.execute("open egg with hands") == "I doubt you could do that without damaging it."
    out = game.execute("open egg with sword")
    assert out.startswith("The egg is now open, but the clumsiness of your attempt")
    assert "golden clockwork canary nestled in the egg.  It seems to" in out
    assert game.holder_of("BEGG") == PLAYER and game.holder_of("EGG") is None
    assert game.otval("BEGG") == 2 and game.otval("BCANA") == 1


def test_poking_the_egg_when_the_canary_is_gone() -> None:
    game = at("WHOUS")
    give(game, "EGG", "LAMP")
    game.remove("GCANA")
    assert game.execute("poke egg with lamp") == (
        "Your rather indelicate handling of the egg has caused it some damage.\n"
        "The egg is now open."
    )
    assert game.holder_of("BEGG") == PLAYER and game.holder_of("BCANA") is None


def test_winding_the_canary() -> None:
    game = at("FORE3")
    give(game, "BCANA")
    assert game.execute("wind broken canary") == (
        "There is an unpleasant grinding noise from inside the canary."
    )
    game.remove("BCANA")
    give(game, "GCANA")
    out = game.execute("wind canary")
    assert out.startswith("The canary chirps, slightly off-key")
    assert game.flag("SING-SONG") and game.holder_of("BAUBL") == "R:FORE3"
    assert game.execute("wind canary") == (
        "The canary chirps blithely, if somewhat tinnily, for a short time."
    )
    game.state.location = "WHOUS"
    assert game.execute("wind mat") == "You cannot wind up a welcome mat."
