from __future__ import annotations

from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import make_game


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


def flame(game: Game, object_id: str) -> None:
    for bit in ("FLAMEBIT", "LIGHTBIT", "ONBIT"):
        game.set_bit(object_id, bit)


def text(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def test_the_entrance_is_barred_until_the_ceremony_is_done() -> None:
    game = at("LLD1")
    look = game.execute("look")
    assert "The way through the gate is barred by evil spirits, who jeer at your" in look
    game.set_flag("LLD-FLAG", True)
    assert "barred by evil spirits" not in game.execute("look")


def test_you_must_be_equipped() -> None:
    game = at("LLD1")
    assert game.execute("exorcise") == "You are not equipped for an exorcism."
    give(game, "BELL", "BOOK", "CANDL")
    assert game.execute("exorcise") == "You must perform the ceremony."


def ring_the_bell() -> Game:
    game = at("LLD1")
    give(game, "BELL", "BOOK", "CANDL")
    game.set_bit("CANDL", "ONBIT")
    out = game.execute("ring bell")
    assert out == (
        "Ding, dong.\n" + text(game, "EXOR1") + "\n"
        "In your confusion, the candles drop to the ground (and they are out)."
    )
    return game


def test_ringing_the_bell_starts_the_ceremony() -> None:
    game = ring_the_bell()
    assert (
        game.flag("XB") and game.holder_of("HBELL") == "R:LLD1" and game.holder_of("BELL") is None
    )
    assert game.holder_of("CANDL") == "R:LLD1" and not game.bit("CANDL", "ONBIT")
    assert game.state.last_it == "HBELL"
    assert game.state.clocks["XBIN"].enabled and game.state.clocks["XBHIN"].enabled


def test_the_whole_ceremony() -> None:
    game = ring_the_bell()
    game.remove("CANDL")
    give(game, "CANDL")
    game.set_bit("CANDL", "ONBIT")
    assert game.execute("inventory").endswith(text(game, "EXOR2"))
    assert game.flag("XC") and not game.state.clocks["XBIN"].enabled
    out = game.execute("read book")
    assert out.endswith(text(game, "EXOR3"))
    assert game.flag("LLD-FLAG") and game.holder_of("GHOST") is None
    assert not game.state.clocks["XCIN"].enabled
    assert game.execute("exorcise").startswith("There is a clap of thunder")
    assert game.state.deaths == 1


def test_a_ceremony_left_unfinished_breaks() -> None:
    game = ring_the_bell()
    game.state.clocks["XBIN"].tick = 1
    out = game.execute("wait")
    assert text(game, "EXOR4") in out and not game.flag("XB")


def test_the_candle_clock_also_breaks_it() -> None:
    game = at("LLD1")
    game.set_flag("XB", True)
    game.set_flag("XC", True)
    game.perform("XC-CINT", "C-INT")
    assert game.flush() == text(game, "EXOR4") + "\n"
    assert not game.flag("XB") and not game.flag("XC")


def test_the_hot_bell() -> None:
    game = at("LLD1")
    give(game, "ADVER", "LAMP")
    game.remove("BELL")
    game.insert("HBELL", "R:LLD1")
    assert game.execute("take bell") == "The bell is very hot and cannot be taken."
    assert game.execute("ring bell") == "The bell is too hot to reach."
    assert game.execute("ring bell with lamp") == "The heat from the bell is too intense."
    assert game.execute("ring bell with leaflet") == "The leaflet burns and is consumed."
    assert game.holder_of("ADVER") is None


def test_water_cools_the_bell() -> None:
    game = at("LLD1")
    game.remove("BELL")
    game.insert("HBELL", "R:LLD1")
    give(game, "WATER")
    game.perform_verb("PORON", "WATER", "HBELL")
    assert game.flush() == (
        "The water cools the bell and is evaporated.\nThe bell appears to have cooled down.\n"
    )
    assert game.holder_of("BELL") == "R:LLD1" and game.holder_of("HBELL") is None
    assert game.holder_of("WATER") is None


def test_the_land_of_the_living_dead() -> None:
    game = at("LLD2")
    assert text(game, "LLD-DESC1") not in game.execute("look")
    assert game.execute("take bodies") == "A force keeps you from taking the bodies."
    flame(game, "LAMP")
    give(game, "LAMP")
    game.perform_verb("BURN", "BODIE", "LAMP")
    out = game.flush()
    assert out.startswith("The voice of the guardian of the dungeon booms out")
    assert game.flag("ON-POLE") and game.holder_of("HPOLE") == "R:LLD2"
    assert game.state.deaths == 1
    game = at("LLD2")
    game.set_flag("ON-POLE", True)
    assert text(game, "LLD-DESC1") in game.execute("look")


def test_the_ghosts() -> None:
    game = at("LLD1")
    give(game, "KNIFE")
    assert game.execute("attack ghosts with knife").startswith(
        "You seem unable to affect these spirits."
    )
    game.perform_verb("ATTAC", "KNIFE", "GHOST")
    assert "How can you attack a spirit with material objects?" in game.flush()


def test_the_black_book() -> None:
    game = at("TEMP2")
    assert game.execute("open book") == "The book is already open to page 569."
    assert game.execute("close book") == "As hard as you try, the book cannot be closed."
    flame(game, "LAMP")
    give(game, "LAMP")
    game.perform_verb("BURN", "BOOK", "LAMP")
    assert game.flush().startswith("A booming voice says 'Wrong, cretin!'")
    assert game.holder_of("BOOK") is None and game.state.deaths == 1


def test_the_skeleton_curses_the_greedy() -> None:
    game = at("MAZE5")
    give(game, "EGG", "LAMP")
    game.perform_verb("EXAMI", "BONES")
    out = game.flush()
    assert out.startswith("A ghost appears in the room and is appalled")
    assert game.contents_of("R:LLD2")[:2] == ["EGG", "BAGCO"]  # yours first, then the room's
    assert game.holder_of("LAMP") == PLAYER and game.holder_of("BAGCO") == "R:LLD2"
