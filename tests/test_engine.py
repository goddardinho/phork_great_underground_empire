from __future__ import annotations

from phork.engine import registry
from phork.engine.parser import Command, parse
from phork.model import State
from tests.helpers import make_game


def test_parse_direction_shortcut_and_articles() -> None:
    assert parse("n") == Command(verb="go", direct="north", raw="n")
    assert parse("take the leaflet").direct == "leaflet"


def test_parse_preposition_splits_objects() -> None:
    cmd = parse("take leaflet from mailbox")
    assert (cmd.verb, cmd.direct, cmd.prep, cmd.indirect) == ("take", "leaflet", "from", "mailbox")


def test_state_round_trips_through_dict() -> None:
    game = make_game()
    game.execute("take leaflet")
    restored = State.from_dict(game.state.to_dict())
    assert restored == game.state


def test_daemon_output_is_appended() -> None:
    game = make_game()
    registry.DAEMONS.append(lambda g: "Tick.")
    try:
        assert game.execute("look").endswith("\nTick.")
    finally:
        registry.DAEMONS.pop()
