from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.engine.services import EndOfInput
from phork.model import PLAYER
from tests.helpers import FixedRandom, make_game


@pytest.fixture(autouse=True)
def plain_routines(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("SWORD",):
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


def test_throwing_the_torch_melts_the_glacier() -> None:
    game = at("ICY")
    give(game, "TORCH")
    out = game.execute("throw torch at glacier")
    assert out.startswith("The torch hits the glacier and explodes into a great ball of flame")
    assert game.holder_of("ICE") is None and game.holder_of("TORCH") == "R:STREA"
    assert game.flag("GLACIER-FLAG") and not game.bit("TORCH", "ONBIT")
    assert game.name("TORCH") == "burned out ivory torch"
    assert game.prop("TORCH", "ODESC1") == "There is a burned out ivory torch here."
    assert game.execute("look").endswith("There is a large passageway leading westward.")


def test_throwing_anything_else_at_the_glacier() -> None:
    game = at("ICY")
    give(game, "ADVER")
    out = game.execute("throw leaflet at glacier")
    assert out == "The glacier is unmoved by your ridiculous attempt.\nThrown."


def test_melting_the_glacier_with_a_flame_drowns_you() -> None:
    game = at("ICY")
    give(game, "TORCH")
    out = game.execute("melt glacier with torch")
    assert out.startswith("Part of the glacier melts, drowning you under a torrent of water.")
    assert game.flag("GLACIER-MELT") and game.state.deaths == 1
    assert game.name("TORCH") == "burned out ivory torch"


def test_melting_the_glacier_with_something_cold() -> None:
    game = at("ICY")
    give(game, "ADVER")
    assert game.execute("melt glacier with leaflet") == (
        "You certainly won't melt it with a leaflet."
    )
    game.set_flag("GLACIER-MELT", True)
    assert "\nPart of the glacier has been melted.\n" in game.execute("look")


def test_the_torch_cannot_be_put_out() -> None:
    game = at("MTORC")
    give(game, "TORCH")
    assert game.execute("turn off torch") == (
        "You burn your hand as you attempt to extinguish the flame."
    )


def test_the_mirror_room_swaps_with_its_twin() -> None:
    game = at("MIRR1")
    game.remove("LAMP")
    game.insert("LAMP", "R:MIRR1")
    game.insert("ADVER", "R:MIRR2")
    game.remove("ADVER")
    game.insert("ADVER", "R:MIRR2")
    assert game.execute("rub mirror") == (
        "There is a rumble from deep within the earth and the room shakes."
    )
    assert game.state.location == "MIRR2"
    assert game.holder_of("LAMP") == "R:MIRR2" and game.holder_of("ADVER") == "R:MIRR1"
    assert game.execute("examine mirror") == "There is an ugly person staring back at you."
    assert game.execute("take mirror") == (
        "Nobody but a greedy surgeon would allow you to attempt that trick."
    )


def test_breaking_the_mirror() -> None:
    game = at("MIRR1")
    game.perform_verb("POKE", "REFL1")
    assert game.flush() == (
        "You have broken the mirror.  I hope you have a seven years supply of\ngood luck handy.\n"
    )
    assert game.flag("MIRROR-MUNG") and not game.lucky
    game.perform_verb("POKE", "REFL1")
    assert game.flush() == "Haven't you done enough already?\n"
    game.perform_verb("RUB", "REFL1")
    assert game.state.location == "MIRR1"
    assert "Unfortunately, the mirror has been destroyed by your recklessness." in game.execute(
        "look"
    )
    assert game.execute("examine mirror") == "The mirror is broken into many pieces."


def echo_game(lines: list[str]) -> tuple[Game, list[str]]:
    queue = list(lines)
    shown: list[str] = []

    def reader(text: str) -> str:
        shown.append(text)
        if not queue:
            raise EndOfInput
        return queue.pop(0)

    game = make_game()
    game.reader = reader
    game.state.location = "ECHO"
    game.set_flag("ALWAYS-LIT", True)
    game.state.thief_active = False
    return game, shown


def test_the_echo_room_repeats_what_you_say_until_you_say_echo() -> None:
    game, shown = echo_game(["hello there", "bug", "feature", "echo"])
    game.apply_room_action("ECHO", "GO-IN")
    # what is printed between one question and the next, then what is left at the end
    assert shown == ["", "hello there\n", "Feature", "That's right."]
    assert game.flush() == "echo\nThe acoustics of the room change subtly.\n"
    assert game.flag("ECHO-FLAG") and not game.bit("BAR", "SACREDBIT")
    game.apply_room_action("ECHO", "GO-IN")  # solved: the room no longer takes over
    assert game.flush() == ""


def test_walking_out_of_the_echo_room() -> None:
    game, _ = echo_game(["east"])
    game.apply_room_action("ECHO", "GO-IN")
    assert game.state.location == "CHAS3"
    assert not game.flag("ECHO-FLAG")


def test_the_echo_room_stops_when_the_input_does() -> None:
    game, _ = echo_game([])
    game.apply_room_action("ECHO", "GO-IN")
    assert game.state.location == "ECHO" and not game.flag("ECHO-FLAG")


def test_the_windy_cave_blows_candles_out() -> None:
    game = at("CAVE2")
    give(game, "CANDL")
    game.rng = FixedRandom(0)
    game.apply_room_action("CAVE2", "GO-IN")
    assert game.flush() == "The cave is very windy at the moment and your candles have blown out.\n"
    assert not game.bit("CANDL", "ONBIT")
    game.set_bit("CANDL", "ONBIT")
    game.rng = FixedRandom(99)
    game.apply_room_action("CAVE2", "GO-IN")
    assert game.bit("CANDL", "ONBIT")


def test_the_granite_and_other_walls() -> None:
    game = at("TEMP1")
    game.insert("GWALL", "R:TEMP1")
    assert game.execute("find granite wall") == "The north wall is solid granite here."
    assert game.execute("examine granite wall") == "I see no granite wall here."
    game = at("LROOM")
    game.insert("GWALL", "R:LROOM")
    assert game.execute("find granite wall") == "There is no granite wall here."
    game = at("WHOUS")
    game.insert("WALL", "R:WHOUS")
    assert game.execute("examine wall") == "I can't see any wall here."


def test_the_rusty_knife() -> None:
    game = at("MAZE5")
    give(game, "SWORD")
    assert game.execute("take knife") == (
        "As you pick up the rusty knife, your sword gives a single pulse\n"
        "of blinding blue light.\nTaken."
    )
    game.insert("TROLL", "R:MAZE5")
    game.perform_verb("SWING", "RKNIF", "TROLL")
    assert game.flush().startswith("As the knife approaches its victim")
    assert game.state.deaths == 1


def test_destroying_a_painting() -> None:
    game = at("GALLE")
    game.perform_verb("MUNG", "PAINT", "LAMP")
    assert game.flush().startswith("Congratulations!  Unlike the other vandals")
    assert game.otval("PAINT") == 0 and game.name("PAINT") == "worthless piece of canvas"
    assert game.prop("PAINT", "ODESC1") == "There is a worthless piece of canvas here."
