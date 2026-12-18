from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.model import PLAYER
from tests.helpers import make_game


@pytest.fixture(autouse=True)
def plain_routines(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("SWORD",):
        monkeypatch.setitem(registry.OBJECT_ACTIONS, name, lambda game, cmd: False)


def at_cyclops() -> Game:
    game = make_game()
    game.state.location = "CYCLO"
    game.set_flag("ALWAYS-LIT", True)
    game.state.thief_active = False
    return game


def give(game: Game, *object_ids: str) -> None:
    for object_id in object_ids:
        game.remove(object_id)
    game.state.contents[PLAYER] = [*game.state.contents.get(PLAYER, []), *object_ids]


def test_the_peppers_make_him_thirsty_and_the_drink_puts_him_to_sleep() -> None:
    game = at_cyclops()
    give(game, "FOOD", "WATER")
    assert game.execute("give water to cyclops") == (
        "The cyclops apparently is not thirsty and refuses your generosity.\n"
        "The water spills to the floor and evaporates immediately."  # WATER-FUNCTION's turn
    )
    give(game, "WATER")
    out = game.execute("give lunch to cyclops")
    assert out.startswith("The cyclops says 'Mmm Mmm.  I love hot peppers!")
    # the clock event fired in the same turn, taking his wrath a step further
    assert game.state.counters["CYCLOWRATH"] == -2 and game.holder_of("FOOD") is None
    assert game.state.clocks["CYCIN"].tick == -1
    assert "gasping" in game.execute("look")
    out = game.execute("give water to cyclops")
    assert out.startswith("The cyclops looks tired and quickly falls fast asleep")
    assert game.flag("CYCLOPS-FLAG") and game.bit("CYCLO", "SLEEPBIT")
    assert not game.bit("CYCLO", "FIGHTBIT")
    assert "The cyclops is sleeping blissfully at the foot of the stairs." in game.execute("look")


def test_waking_him_makes_him_angry() -> None:
    game = at_cyclops()
    game.set_flag("CYCLOPS-FLAG", True)
    game.set_bit("CYCLO", "SLEEPBIT")
    game.state.counters["CYCLOWRATH"] = -3
    game.perform_verb("KICK", "CYCLO")
    assert game.flush().startswith("The cyclops yawns and stares at the thing that woke him up.")
    assert not game.flag("CYCLOPS-FLAG") and game.bit("CYCLO", "FIGHTBIT")
    assert game.state.counters["CYCLOWRATH"] == 3 and not game.bit("CYCLO", "SLEEPBIT")


def test_other_gifts_and_remarks() -> None:
    game = at_cyclops()
    give(game, "GARLI", "LAMP")
    assert game.execute("give garlic to cyclops") == (
        "The cyclops may be hungry, but there is a limit."
    )
    assert game.execute("give lamp to cyclops") == "The cyclops is not so stupid as to eat THAT!"
    assert game.execute("take cyclops") == "The cyclops doesn't take kindly to being grabbed."
    give(game, "ROPE")
    assert game.execute("tie rope to cyclops") == (
        "You cannot tie the cyclops, though he is fit to be tied."
    )
    give(game, "LAMP")
    assert game.execute("poke cyclops with lamp") == (
        "'Do you think I'm as stupid as my father was?', he says, dodging.\n"
        "The cyclops seems somewhat agitated."  # CYCIN is now counting every turn
    )
    assert game.state.clocks["CYCIN"].tick == -1


def test_the_cyclops_grows_more_agitated_and_then_eats_you() -> None:
    game = at_cyclops()
    game.state.counters["CYCLOWRATH"] = 1
    game.perform("CYCLOPS", "C-INT")
    assert game.flush() == ("The cyclops appears to be getting more agitated.\n")
    assert game.state.counters["CYCLOWRATH"] == 2
    game.state.counters["CYCLOWRATH"] = 6
    game.perform("CYCLOPS", "C-INT")
    assert game.flush().startswith(
        "The cyclops, tired of all of your games and trickery, eats you."
    )
    assert game.state.deaths == 1 and not game.state.clocks["CYCIN"].enabled


def test_the_event_stops_when_you_leave() -> None:
    game = at_cyclops()
    game.state.location = "LROOM"
    game.perform("CYCLOPS", "C-INT")
    assert not game.state.clocks["CYCIN"].enabled


def test_looking_around_the_room() -> None:
    game = at_cyclops()
    look = game.execute("look")
    assert (
        look.splitlines()[1]
        == "This room has an exit on the west side, and a staircase leading up."
    )
    assert str(game.world.strings["CYCLOLOOK"]) in look
    game.set_flag("MAGIC-FLAG", True)
    assert "cyclops-sized hole" in game.execute("look")
    game.set_flag("MAGIC-FLAG", False)
    game.state.counters["CYCLOWRATH"] = 2
    assert str(game.world.strings["CYCLOEYE"]) in game.execute("look")
