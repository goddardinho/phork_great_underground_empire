from __future__ import annotations

from phork.actions.villains import infested
from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import FixedRandom, ScriptedRandom, make_game


def at(room: str) -> Game:
    game = make_game()
    game.state.location = room
    game.set_flag("ALWAYS-LIT", True)
    return game


def give(game: Game, *object_ids: str) -> None:
    for object_id in object_ids:
        game.remove(object_id)
    game.state.contents[PLAYER] = [*game.state.contents.get(PLAYER, []), *object_ids]


def test_the_sword_glows_near_the_troll_and_stops_when_it_is_left_behind() -> None:
    game = at("CELLA")
    game.remove("SWORD")
    game.insert("SWORD", "R:CELLA")
    assert game.execute("take sword") == "Taken.\nYour sword is glowing with a faint blue glow."
    game.rng = FixedRandom(99)
    out = game.execute("east")
    assert "Your sword has begun to glow very brightly." in out
    out = game.execute("west")
    assert "Your sword is glowing with a faint blue glow." in out
    assert game.execute("drop sword") == "Dropped."
    assert game.state.sword_demon is False  # the demon noticed at the end of that turn


def test_a_room_is_infested_by_the_thiefs_demon_even_if_he_is_not_there_to_see() -> None:
    game = at("CELLA")
    game.state.thief_room = "CELLA"
    game.state.thief_active = True
    assert game.holder_of("THIEF") != "R:CELLA"
    assert infested(game, "CELLA")
    game.state.thief_active = False
    assert not infested(game, "CELLA")
    assert infested(game, "MTROL")  # the troll, lying there


def test_the_axe_is_too_hot() -> None:
    game = at("MTROL")
    game.remove("AXE")
    game.insert("AXE", "R:MTROL")
    game.set_bit("AXE", "OVISON")
    assert game.execute("take axe") == "The troll's axe seems white-hot.  You can't hold on to it."


def test_the_troll_takes_gifts_and_eats_them() -> None:
    game = at("MTROL")
    game.rng = FixedRandom(99)
    give(game, "LAMP")
    out = game.execute("give lamp to troll")
    assert out.startswith("The troll, who is not overly proud, graciously accepts the gift\n")
    assert "gleefully eats it." in out and game.holder_of("LAMP") is None


def test_a_thrown_knife_is_thrown_back_and_angers_the_troll() -> None:
    game = at("MTROL")
    give(game, "KNIFE")
    game.perform_verb("THROW", "KNIFE", "TROLL")
    out = game.flush()
    assert out.startswith("The troll, who is remarkably coordinated, catches the knife\n")
    assert "He does\nnot look pleased." in out
    assert game.bit("TROLL", "FIGHTBIT")


def test_touching_the_troll() -> None:
    game = at("MTROL")
    game.rng = FixedRandom(99)
    assert game.execute("move troll").startswith(
        'The troll spits in your face, saying "Better luck next time."'
    )


def test_a_defeated_troll_opens_the_way() -> None:
    game = at("MTROL")
    assert game.execute("east") == "The troll fends you off with a menacing gesture."
    game.perform("TROLL", "OUT!")
    assert game.flag("TROLL-FLAG") and not game.bit("AXE", "OVISON")
    assert "An unconscious troll is sprawled on the floor." in game.execute("look")
    game.state.ostrength["TROLL"] = -5
    game.perform("TROLL", "IN!")
    assert not game.flag("TROLL-FLAG") and game.bit("AXE", "OVISON")
    assert "A nasty-looking troll, brandishing a bloody axe" in game.execute("look")


def test_the_disarmed_troll_pleads_and_the_armed_one_snatches_its_axe() -> None:
    game = at("MTROL")
    game.remove("AXE")
    game.insert("AXE", "R:MTROL")
    game.rng = ScriptedRandom([0])  # PROB 75 succeeds
    assert game.perform("TROLL", "FGHT?")
    assert game.holder_of("AXE") == "O:TROLL"
    assert (
        game.flush() == "The troll, now worried about this encounter, recovers his bloody\naxe.\n"
    )
    game.remove("AXE")
    game.insert("AXE", "R:CELLA")
    assert game.perform("TROLL", "FGHT?")
    assert game.flush().startswith("The troll, disarmed, cowers in terror")
