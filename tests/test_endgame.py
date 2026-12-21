from __future__ import annotations

from phork.actions.endgame import password
from phork.engine import Game
from phork.model import PLAYER, State
from tests.helpers import make_game


def at(room: str, *carried: str) -> Game:
    game = make_game()
    game.state.location = room
    game.state.thief_active = False
    for object_id in carried:
        game.remove(object_id)
    game.state.contents[PLAYER] = list(carried)
    return game


def test_full_score_brings_the_herald_fifteen_moves_later() -> None:
    game = at("LROOM")
    game.state.score = game.state.raw_score = game.score_max - 1
    game.score_upd(1)
    assert game.state.clocks["EGHER"].enabled and game.state.clocks["EGHER"].tick == 15
    assert not game.flag("END-GAME")
    out = ""
    for _ in range(15):
        out += game.execute("wait")
    assert out.count("Suddenly a sinister wraithlike figure, cloaked and hooded") == 1
    assert game.flag("END-GAME")


def test_one_death_lowers_the_score_that_brings_the_herald() -> None:
    game = at("LROOM")
    game.state.score = game.state.raw_score = game.score_max - 10
    game.score_upd(0)
    assert game.state.clocks["EGHER"].tick == 0
    game.state.deaths = 1
    game.score_upd(0)
    assert game.state.clocks["EGHER"].tick == 15


def test_waiting_in_the_dark_crypt_with_the_door_shut() -> None:
    game = at("CRYPT", "LAMP", "SWORD", "KEYS", "MATCH")
    game.set_flag("END-GAME", True)
    game.execute("turn on lamp")
    assert (
        game.execute("open tomb")
        == "The door of the crypt is extremely heavy, but it opens easily."
    )
    assert game.execute("open tomb") == "The crypt is already open."
    assert "The door is open." in game.execute("look")
    assert game.execute("close tomb") == "The crypt is closed."
    assert game.execute("close tomb") == "The crypt is already closed."
    game.execute("turn off lamp")
    out = ""
    for _ in range(4):
        out += game.execute("wait")
    assert "You are now ready to face the ultimate challenge of\nZork." in out
    assert "Top of Stairs\n" in out
    assert game.state.location == "TSTRS" and game.flag("INCANT-OK")
    assert game.contents_of(PLAYER) == ["LAMP", "SWORD"]
    assert not game.bit("LAMP", "ONBIT") and game.bit("LAMP", "LIGHTBIT")
    assert not game.state.clocks["LNTIN"].enabled and game.state.clocks["LNTIN"].tick == 350
    assert game.state.eg_score == 15 and game.state.score == 0
    assert not game.state.clocks["EGHER"].enabled


def test_a_light_in_the_crypt_keeps_you_waiting() -> None:
    game = at("CRYPT", "LAMP")
    game.set_flag("END-GAME", True)
    game.execute("turn on lamp")
    game.execute("close tomb")
    for _ in range(7):
        game.execute("wait")
    assert game.state.location == "CRYPT"
    assert game.state.clocks["STRTE"].tick > 0


def test_things_you_carry_are_lost_and_candles_stop_burning() -> None:
    game = at("CRYPT", "LAMP", "CANDL", "KEYS")
    game.set_flag("END-GAME", True)
    game.clock_enable("CNDIN")
    game.clear_bit("CANDL", "ONBIT")
    game.state.sword_demon = False
    game.state.thief_active = True
    game.execute("turn on lamp")
    game.execute("close tomb")
    game.execute("turn off lamp")
    game.state.clocks["STRTE"].tick = 1
    game.execute("wait")
    assert game.state.location == "TSTRS"
    assert game.contents_of(PLAYER) == ["LAMP", "SWORD"]
    assert game.holder_of("CANDL") is None
    assert not game.state.clocks["CNDIN"].enabled
    assert game.state.sword_demon and not game.state.thief_active


def test_score_in_the_end_game() -> None:
    game = at("TSTRS")
    game.set_flag("END-GAME", True)
    game.state.eg_score = 35
    game.state.moves = 9
    out = game.execute("score")
    assert out.startswith("\nYour score in the end game would be 35 [total of 100 points], in 10")
    assert out.endswith("This score gives you the rank of Advanced Cheater.")
    game.state.eg_score = 100
    assert "Dungeon Master" in game.execute("score")
    game.state.eg_score = 80
    assert "Super Cheater" in game.execute("score")


def test_death_in_the_end_game_is_final() -> None:
    game = at("TSTRS", "LAMP")
    game.set_flag("END-GAME", True)
    game.state.eg_score = 20
    from phork.engine.death import jigs_up

    jigs_up(game, "You die.")
    assert game.finished
    assert game.state.deaths == 0 and game.state.eg_score == 10
    out = game.flush()
    assert "Normally I could attempt to rectify your condition" in out
    assert "Your score in the end game is 10 [total of 100 points]" in out


def test_the_incantation() -> None:
    game = at("LROOM", "LAMP")
    game.user = "RANDY"
    assert game.execute("incant") == "That incantation seems to have been a failure."
    assert game.execute('incant "xyzzy"') == "That spell has no obvious effect."
    assert game.execute('incant "xyzzy plugh"') == (
        "That spell doesn't appear to have done anything useful."
    )
    other = password("RANDY", "PLUGH")
    spell = f'incant "{other.lower()} plugh"'
    out = game.execute(spell)
    assert out.startswith("As the last syllable of your spell fades into silence, darkness\n")
    assert game.state.location == "TSTRS" and game.flag("END-GAME")
    assert game.state.spell == other
    assert game.execute(spell).startswith("Incantations are useless once you have gotten this far.")


def test_either_word_may_come_first() -> None:
    game = at("LROOM")
    game.user = "RANDY"
    other = password("RANDY", "PLUGH")
    game.execute(f'incant "plugh {other.lower()}"')
    assert game.state.location == "TSTRS"


def test_the_end_game_tells_you_the_partner_of_a_word() -> None:
    game = at("TSTRS")
    game.user = "RANDY"
    game.set_flag("END-GAME", True)
    game.set_flag("INCANT-OK", True)
    assert (
        game.execute('incant "plugh"')
        == f'A hollow voice replies: "PLUGH {password("RANDY", "PLUGH")}".'
    )
    assert game.state.spell == "PLUGH"
    assert game.execute('incant "plugh"').startswith("Incantations are useless")


def test_incantations_are_useless_once_the_stone_room_has_been_seen() -> None:
    game = at("LROOM")
    game.state.seen_rooms.add("MRANT")
    assert game.execute('incant "a b"').startswith("Incantations are useless")


def test_passwords_are_five_letters_and_depend_on_the_name() -> None:
    assert len(password("RANDY", "PLUGH")) == 5
    assert password("RANDY", "PLUGH").isalpha()
    assert password("RANDY", "PLUGH") != password("MIKE", "PLUGH")
    assert password("A", "A") == password("A", "AAAAA")


def test_the_end_game_survives_a_save() -> None:
    game = at("TSTRS")
    game.state.eg_score = 25
    game.state.spell = "PLUGH"
    restored = State.from_dict(game.state.to_dict())
    assert (restored.eg_score, restored.spell) == (25, "PLUGH")
