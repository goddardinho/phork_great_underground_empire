from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.model import PLAYER
from tests.helpers import make_game


@pytest.fixture(autouse=True)
def plain_routines(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("MAT-FUNCTION",):
        monkeypatch.setitem(registry.OBJECT_ACTIONS, name, lambda game, cmd: False)


def at(room: str) -> Game:
    game = make_game()
    game.state.location = room
    game.set_flag("ALWAYS-LIT", True)
    game.state.thief_active = False
    return game


def give(game: Game, *object_ids: str) -> None:
    for object_id in object_ids:
        game.remove(object_id)
    game.state.contents[PLAYER] = [*game.state.contents.get(PLAYER, []), *object_ids]


def test_the_dam_and_its_tide() -> None:
    game = at("DAM")
    look = game.execute("look")
    assert str(game.world.strings["HTIDE-DESC"]) in look
    assert "There is a control panel here." in look and "glowing" not in look
    game.set_flag("LOW-TIDE", True)
    game.set_flag("GATE-FLAG", True)
    look = game.execute("look")
    assert str(game.world.strings["LTIDE-DESC"]) in look
    assert look.endswith("The green bubble is glowing.")


def test_the_bolt_needs_the_gates_and_the_wrench() -> None:
    game = at("DAM")
    give(game, "WRENC", "PUTTY")
    assert game.execute("turn bolt with putty") == (
        "The bolt won't turn using the viscous material."
    )
    assert game.execute("turn bolt with wrench") == "The bolt won't turn with your best effort."
    game.set_flag("GATE-FLAG", True)
    out = game.execute("turn bolt with wrench")
    assert out == "The sluice gates open and water pours through the dam."
    assert game.flag("LOW-TIDE") and game.bit("TRUNK", "OVISON")
    assert game.room_bit("RESER", "RLANDBIT") and not game.room_bit("RESER", "RWATERBIT")
    assert "RESER" not in game.state.seen_rooms and not game.bit("COFFI", "SACREDBIT")
    out = game.execute("turn bolt with wrench")
    assert out == "The sluice gates close and water starts to collect behind the dam."
    assert not game.flag("LOW-TIDE") and game.room_bit("RESER", "RWATERBIT")
    assert not game.room_bit("RESER", "RLANDBIT")


def test_the_closing_gates_hide_the_trunk() -> None:
    game = at("DAM")
    give(game, "WRENC")
    game.set_flag("GATE-FLAG", True)
    game.set_flag("LOW-TIDE", True)
    game.set_bit("TRUNK", "OVISON")
    game.execute("turn bolt with wrench")
    assert not game.bit("TRUNK", "OVISON")


def test_the_buttons() -> None:
    game = at("MAINT")
    assert game.execute("push yellow button") == "Click."
    assert game.flag("GATE-FLAG")
    assert game.execute("push brown button") == "Click."
    assert not game.flag("GATE-FLAG")
    game.set_room_bit("MAINT", "RLIGHTBIT")
    assert game.execute("push red button") == "The lights within the room shut off."
    assert game.execute("push red button") == "The lights within the room come on."


def test_the_blue_button_springs_a_leak_that_floods_the_room() -> None:
    game = at("MAINT")
    out = game.execute("push blue button")
    assert out.startswith("There is a rumbling sound and a stream of water appears to burst")
    assert "RGWATER" in game.room_gbits("MAINT")
    assert game.bit("LEAK", "OVISON") and game.state.clocks["MNTIN"].tick == -1
    assert game.state.counters["WATER-LEVEL"] == 2  # the event fired in the same turn
    depths = game.world.strings["DROWNINGS"]
    game.state.counters["WATER-LEVEL"] = 6
    assert f"The water level here is now {depths[3]}" in game.execute("wait")
    game.state.counters["WATER-LEVEL"] = 15
    out = game.execute("look")
    assert "I'm afraid you have done drowned yourself." in out and game.state.deaths == 1
    assert game.room_bit("MAINT", "RMUNGBIT") and game.state.clocks["MNTIN"].tick == 0


def test_the_leak_is_plugged_with_putty_only() -> None:
    game = at("MAINT")
    give(game, "PUTTY", "LAMP")
    game.execute("push blue button")
    assert "With a lamp?" in game.execute("plug leak with lamp")
    game.state.counters["WATER-LEVEL"] = 3
    assert game.execute("plug leak with putty").startswith(
        "By some miracle of elven technology, you have managed to stop the\nleak in the dam."
    )
    assert game.state.counters["WATER-LEVEL"] == -1 and game.state.clocks["MNTIN"].tick == 0
    assert game.execute("push blue button") == "The blue button appears to be jammed."


def test_the_tube_of_putty() -> None:
    game = at("MAINT")
    give(game, "TUBE", "ADVER")
    assert game.execute("squeeze tube") == "The tube is closed."
    game.set_bit("TUBE", "OPENBIT")
    assert game.execute("put leaflet in tube") == "It won't fit."  # the putty fills it
    assert game.execute("squeeze tube") == "The viscous material oozes into your hand."
    assert game.holder_of("PUTTY") == PLAYER
    assert game.execute("squeeze tube") == "The tube is apparently empty."
    assert game.execute("put leaflet in tube") == "The tube refuses to accept anything."


def test_the_tool_chests() -> None:
    game = at("MAINT")
    assert game.execute("examine chests") == "The chests are all empty."
    assert game.execute("take chests") == "The chests are fastened to the walls."


def test_the_reservoir_rooms() -> None:
    game = at("RESES")
    assert "south shore of a large reservoir" in game.execute("look")
    game.set_flag("LOW-TIDE", True)
    out = game.execute("look")
    assert "to the north of which was formerly a reservoir." in out
    assert str(game.world.strings["RESDESC"]) in out
    game = at("RESEN")
    assert "north of a large reservoir" in game.execute("look")
    game = at("RESER")
    game.set_flag("LOW-TIDE", True)
    assert "now a large\nmud pile." in game.execute("look")


def test_the_cliffs_the_falls_and_the_rainbow() -> None:
    game = at("WCLF1")
    give(game, "RBOAT")
    game.apply_room_action("WCLF1", "GO-IN")
    assert not game.flag("DEFLATE")
    game.remove("RBOAT")
    game.apply_room_action("WCLF1", "GO-IN")
    assert game.flag("DEFLATE")
    game.insert("WCLIF", "R:WCLF1")
    game.perform_verb("CLUP", "WCLIF")
    assert game.flush() == "The cliff is too steep for climbing.\n"
    game = at("FALLS")
    assert "A beautiful rainbow can be seen over the falls and to the east." in game.execute("look")


def test_waving_the_stick() -> None:
    game = at("FALLS")
    give(game, "STICK")
    out = game.execute("wave stick")
    assert out.startswith("Suddenly, the rainbow appears to become solid")
    assert game.flag("RAINBOW") and game.bit("POT", "OVISON")
    assert "A solid rainbow spans the falls." in game.execute("look")
    assert game.execute("wave stick") == (
        "The rainbow seems to have become somewhat run-of-the-mill."
    )
    game.state.location = "RAINB"
    game.set_flag("RAINBOW", True)
    game.execute("wave stick")
    assert game.state.deaths == 1 and not game.flag("RAINBOW")
    game = at("WHOUS")
    give(game, "STICK")
    assert game.execute("wave stick").startswith("Waving")


def test_going_over_the_falls_and_the_buoy() -> None:
    game = at("FCHMP")
    game.apply_room_action("FCHMP", "GO-IN")
    assert game.flush().startswith("Unfortunately, a rubber raft")
    assert game.state.deaths == 1
    game = at("RIVR4")
    give(game, "BUOY")
    game.apply_room_action("RIVR4", "WALK")
    assert game.flush() == "Something seems funny about the feel of the buoy.\n"
    game.apply_room_action("RIVR4", "WALK")
    assert game.flush() == ""


def test_the_pleak_is_out_of_reach() -> None:
    game = at("WHOUS")
    game.insert("PLEAK", "R:WHOUS")
    game.perform_verb("PLUG", "PLEAK", "LAMP")
    assert game.flush() == "The leak is too high above you to reach.\n"
