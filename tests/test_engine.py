from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.engine.parser import Command
from phork.engine.registry import MissingAction
from phork.model import State
from tests.helpers import WORLD_PATH, FixedRandom, make_game


def test_state_round_trips_through_dict() -> None:
    game = make_game()
    game.begin()
    for command in ("open mailbox", "take leaflet", "north"):
        game.execute(command)
    assert State.from_dict(game.state.to_dict()) == game.state


def test_daemon_output_is_appended() -> None:
    game = make_game()
    game.begin()
    registry.DAEMONS.append(lambda g: g.tell("Tick."))
    try:
        assert game.execute("inventory").endswith("\nTick.")
    finally:
        registry.DAEMONS.pop()


def test_leaflet_text_comes_from_the_data() -> None:
    game = make_game()
    game.begin()
    game.execute("open mailbox")
    # READ takes the leaflet first (its syntax says TRY), then reads it.
    assert game.execute("read leaflet") == "Taken.\n" + str(game.prop("ADVER", "OREAD"))


def test_entering_a_room_scores_its_value_once() -> None:
    game = make_game()
    for command in ("north", "east", "open window", "west"):
        game.execute(command)
    assert (game.state.score, game.state.raw_score) == (10, 10)
    game.execute("east")
    game.execute("west")
    assert game.state.score == 10


def test_maximum_score_is_616() -> None:
    assert make_game().score_max == 616


def test_unmovable_object_gets_one_of_the_yuks() -> None:
    game = make_game()
    assert game.execute("take mailbox") in game.world.strings["YUKS"]


def test_dark_room_hides_objects_and_blocks_naming() -> None:
    game = make_game()
    for command in ("north", "east", "open window", "west", "up"):
        game.execute(command)
    assert game.state.location == "ATTIC" and not game.lit()
    assert game.execute("take gnome") == "It is too dark in here to see."


def test_carried_lit_lamp_lights_a_dark_room() -> None:
    game = make_game()
    game.state.location = "ATTIC"
    assert not game.lit()
    game.state.contents["PLAYER"] = ["LAMP"]
    game.set_bit("LAMP", "ONBIT")
    assert game.lit()


def test_unported_behaviour_fails_loudly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(registry.OBJECT_ACTIONS, "BEAM-FUNCTION")
    game = make_game()
    game.insert("RBEAM", "R:WHOUS")
    with pytest.raises(MissingAction, match="BEAM-FUNCTION"):
        game.execute("take beam")


def test_committed_world_loads() -> None:
    assert make_game().world.start == "WHOUS" and WORLD_PATH.exists()


def carrying_lamp() -> Game:
    game = make_game()
    game.state.location = "LROOM"
    game.state.contents["R:LROOM"].remove("LAMP")
    game.state.contents["PLAYER"] = ["LAMP"]
    return game


def test_lamp_burns_down_in_stages() -> None:
    game = carrying_lamp()
    game.execute("turn on lamp")
    stages: dict[int, str] = {}
    for turn in range(2, 500):
        out = game.execute("look")
        if "lamp" in out.lower():
            stages[turn] = out.splitlines()[-1]
    dimmer = "The lamp appears to be getting dimmer."
    assert stages == {
        350: dimmer,
        400: dimmer,
        430: dimmer,
        450: dimmer,
        460: "The lamp is dying.",
        464: "I hope you have more light than from a lamp.",
    }
    assert not game.bit("LAMP", "ONBIT") and not game.bit("LAMP", "LIGHTBIT")
    assert game.execute("turn on lamp") == "You can't turn that on."


def test_lamp_clock_only_runs_while_the_lamp_is_on() -> None:
    game = carrying_lamp()
    for _ in range(20):
        game.execute("look")
    assert game.state.clocks["LNTIN"].tick == 350
    game.execute("turn on lamp")
    game.execute("turn off lamp")
    assert game.state.clocks["LNTIN"].tick == 349
    for _ in range(20):
        game.execute("look")
    assert game.state.clocks["LNTIN"].tick == 349


def test_clocks_do_not_run_when_the_command_did_not_parse() -> None:
    game = carrying_lamp()
    game.execute("turn on lamp")
    assert game.execute("foobarbaz") == "I don't know the word 'foobarbaz'."
    assert game.execute("take sword wand") == "I don't know the word 'wand'."
    assert game.state.clocks["LNTIN"].tick == 349


def test_thrown_lamp_breaks_and_stops_its_clock() -> None:
    game = carrying_lamp()
    game.execute("turn on lamp")
    assert game.apply_object("LAMP", Command(verb="THROW"))
    assert game._output() == "The lamp has smashed into the floor and the light has gone out."
    assert game.holder_of("LAMP") is None and game.holder_of("BLAMP") == "R:LROOM"
    assert not game.state.clocks["LNTIN"].enabled


def dark_cellar(roll: int, lucky: bool = True) -> Game:
    game = make_game()
    game.rng = FixedRandom(roll)
    game.state.location = "CELLA"
    game.state.globals["LUCKY"] = lucky
    return game


def test_walking_in_the_dark_is_blocked_or_fatal() -> None:
    game = dark_cellar(0)
    assert game.execute("east") == "There is a wall there."
    assert game.execute("north") == "You can't go that way."
    assert game.state.location == "CELLA"
    assert "slavering fangs" in dark_cellar(99).execute("north")
    assert "fearsome grue slithered" in dark_cellar(99).execute("east")


def test_bad_luck_makes_the_dark_less_deadly() -> None:
    assert "fearsome grue" in dark_cellar(40).execute("east")
    assert dark_cellar(40, lucky=False).execute("east") == "There is a wall there."


def test_a_routine_name_can_only_be_registered_once(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "OBJECT_ACTIONS", dict(registry.OBJECT_ACTIONS))
    monkeypatch.setattr(registry, "VERBS", dict(registry.VERBS))
    with pytest.raises(ValueError, match="WALL-FUNCTION is registered twice"):
        registry.object_action("WALL-FUNCTION")(lambda game, cmd: False)
    with pytest.raises(ValueError, match="TAKE is registered twice"):
        registry.verb("TAKE")(lambda game, cmd: False)
