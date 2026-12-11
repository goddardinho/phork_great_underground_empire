from __future__ import annotations

import pytest

from phork.engine import registry
from phork.engine.parser import parse
from phork.engine.registry import MissingAction
from phork.model import State, Vocabulary
from tests.helpers import WORLD_PATH, make_game


def vocab() -> Vocabulary:
    return make_game().world.vocabulary


def test_parse_direction_and_synonyms() -> None:
    assert parse("n", vocab()).direction == "NORTH"
    assert parse("walk out", vocab()).direction == "EXIT"
    cmd = parse("get the leaflet", vocab())
    assert (cmd.verb, cmd.direct) == ("TAKE", ("LEAFL",))


def test_parse_uses_five_letters_and_keeps_typed_text() -> None:
    cmd = parse("examine mailbox", vocab())
    assert cmd.verb == "EXAMI" and cmd.direct == ("MAILB",) and cmd.direct_text == "mailbox"


def test_parse_preposition_rewrites_the_verb() -> None:
    assert parse("look at mailbox", vocab()).verb == "LKAT"
    assert parse("turn on lamp", vocab()).verb == "TRNON"
    cmd = parse("take leaflet from mailbox", vocab())
    assert (cmd.verb, cmd.direct, cmd.prep, cmd.indirect) == (
        "TAKE",
        ("LEAFL",),
        "FROM",
        ("MAILB",),
    )


def test_unknown_word_and_blank_input() -> None:
    game = make_game()
    assert parse("foobarbaz", vocab()).unknown == "foobarbaz"
    assert game.execute("   ") == ""
    assert game.state.moves == 0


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
    assert game.execute("read leaflet") == game.prop("ADVER", "OREAD")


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
    assert game.execute("take rope") == "It is too dark in here to see."


def test_carried_lit_lamp_lights_a_dark_room() -> None:
    game = make_game()
    game.state.location = "ATTIC"
    assert not game.lit()
    game.state.contents["PLAYER"] = ["LAMP"]
    game.set_bit("LAMP", "ONBIT")
    assert game.lit()


def test_unported_behaviour_fails_loudly() -> None:
    game = make_game()
    game.state.contents["PLAYER"] = ["LAMP"]
    with pytest.raises(MissingAction, match="lamp clock"):
        game.execute("turn on lamp")
    with pytest.raises(MissingAction, match="MAT-FUNCTION"):
        game.execute("take mat")
    with pytest.raises(MissingAction, match="verb ATTAC"):
        game.execute("attack mailbox")


def test_committed_world_loads() -> None:
    assert make_game().world.start == "WHOUS" and WORLD_PATH.exists()
