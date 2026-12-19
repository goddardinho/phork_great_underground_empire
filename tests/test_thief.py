from __future__ import annotations

from phork.actions.thief import advance, robber
from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import FixedRandom, make_game


def at(room: str) -> Game:
    game = make_game()
    game.state.location = room
    return game


def give(game: Game, *object_ids: str) -> None:
    for object_id in object_ids:
        game.remove(object_id)
    game.state.contents[PLAYER] = [*game.state.contents.get(PLAYER, []), *object_ids]


def thief_with(game: Game, room: str) -> None:
    game.state.thief_room = room
    game.state.thief_flag = False


def test_the_thief_starts_active_and_moves_through_the_rooms_in_order() -> None:
    game = make_game()
    assert game.state.thief_active and game.state.thief_room == game.world.room_order[0]
    seen = []
    for _ in range(40):
        advance(game)
        room = game.state.thief_room
        seen.append(room)
        assert game.room_bit(room, "RLANDBIT")
        assert not game.room_bit(room, "RSACREDBIT")
    assert len(set(seen)) > 10
    assert game.state.thief_index == (game.world.room_order.index(seen[-1]) + 1) % len(
        game.world.room_order
    )


def test_he_leans_against_the_wall_of_a_dark_room_you_are_in() -> None:
    game = at("MAZE1")
    thief_with(game, "MAZE1")
    game.rng = FixedRandom(0)
    assert robber(game)
    assert game.flush() == (
        "Someone carrying a large bag is casually leaning against one of the\n"
        "walls here.  He does not speak, but it is clear from his aspect that\n"
        "the bag will be taken only over his dead body.\n"
    )
    assert game.holder_of("THIEF") == "R:MAZE1" and game.state.thief_flag


def test_he_robs_you_in_the_dark_and_goes() -> None:
    game = at("MAZE1")
    thief_with(game, "MAZE1")
    game.rng = FixedRandom(99)
    give(game, "EGG", "LAMP")
    robber(game)
    out = game.flush()
    assert out.startswith("A seedy-looking individual with a large bag just wandered through\n")
    assert "EGG" in game.state.thief_bag and game.holder_of("EGG") is None
    assert game.holder_of("LAMP") == PLAYER  # the lamp is worth nothing to him
    assert game.holder_of("THIEF") is None


def test_he_finds_nothing_of_value() -> None:
    game = at("MAZE1")
    thief_with(game, "MAZE1")
    game.rng = FixedRandom(99)
    robber(game)
    assert game.flush() == (
        "A 'lean and hungry' gentleman just wandered through, carrying a\n"
        "large bag.  Finding nothing of value, he left disgruntled.\n"
    )


def test_he_leaves_lit_rooms_alone() -> None:
    game = at("LROOM")
    thief_with(game, "LROOM")
    game.rng = FixedRandom(0)
    give(game, "EGG")
    robber(game)
    assert game.holder_of("EGG") == PLAYER and "Someone carrying" not in game.flush()


def test_his_treasure_room_collects_what_is_valuable() -> None:
    game = at("WHOUS")
    thief_with(game, "TREAS")
    game.state.thief_bag = ["EGG", "LAMP"]
    game.rng = FixedRandom(99)
    robber(game)
    assert game.holder_of("EGG") == "R:TREAS" and game.bit("EGG", "OPENBIT")
    assert game.flag("EGG-SOLVE") and "EGG" not in game.state.thief_bag


def test_he_drops_what_is_worthless() -> None:
    game = at("MAZE1")
    thief_with(game, "MAZE1")
    game.state.thief_flag = True
    game.state.thief_bag = ["LAMP"]
    game.rng = FixedRandom(0)
    robber(game)
    assert game.state.thief_bag == [] and game.holder_of("LAMP") is not None


def test_gifts_to_the_thief() -> None:
    game = at("LROOM")
    game.insert("THIEF", "R:LROOM")
    give(game, "EGG", "LAMP")
    game.perform_verb("GIVE", "EGG", "THIEF")
    assert game.flush() == (
        "The thief is taken aback by your unexpected generosity, but accepts\n"
        "the jewel-encrusted egg and stops to admire its beauty.\n"
    )
    assert game.flag("THIEF-ENGROSSED") and game.state.thief_bag == ["EGG"]
    game.perform_verb("GIVE", "LAMP", "THIEF")
    assert game.flush() == "The thief places the lamp in his bag and thanks\nyou politely.\n"


def test_a_thrown_knife() -> None:
    game = at("LROOM")
    game.insert("THIEF", "R:LROOM")
    give(game, "KNIFE")
    game.rng = FixedRandom(99)
    game.perform_verb("THROW", "KNIFE", "THIEF")
    assert game.flush().startswith("You missed.  The thief makes no attempt to take the knife")
    assert game.bit("THIEF", "FIGHTBIT")
    game = at("LROOM")
    game.insert("THIEF", "R:LROOM")
    game.state.thief_bag = ["EGG"]
    give(game, "KNIFE")
    game.rng = FixedRandom(0)
    game.perform_verb("THROW", "KNIFE", "THIEF")
    assert game.flush() == (
        "You evidently frightened the robber, though you didn't hit him.  He\n"
        "flees, but the contents of his bag fall on the floor.\n"
    )
    assert game.holder_of("EGG") == "R:LROOM" and game.holder_of("THIEF") is None


def test_he_cannot_be_taken() -> None:
    game = at("LROOM")
    game.insert("THIEF", "R:LROOM")
    assert game.execute("take thief") == "Once you got him, what would you do with him?"


def test_the_dead_thief_leaves_his_booty() -> None:
    game = at("TREAS")
    game.insert("THIEF", "R:TREAS")
    game.state.thief_bag = ["COIN"]
    game.perform("ROBBER-FUNCTION", "DEAD!")
    out = game.flush()
    assert out.startswith("  His booty remains.\n")
    assert game.holder_of("COIN") == "R:TREAS" and not game.state.thief_active
    assert (
        "As the thief dies, the power of his magic decreases, and his\ntreasures reappear:" in out
    )
    assert "  A priceless zorkmid" in out


def test_the_stiletto_is_snatched_back() -> None:
    game = at("LROOM")
    game.remove("STILL")
    game.insert("STILL", "R:LROOM")
    assert game.perform("ROBBER-FUNCTION", "FGHT?")
    assert game.holder_of("STILL") == "O:THIEF"
    assert game.flush().startswith("The robber, somewhat surprised at this turn of events")
    assert not game.perform("ROBBER-FUNCTION", "FGHT?")


def test_unconscious_and_revived() -> None:
    game = at("LROOM")
    game.perform("ROBBER-FUNCTION", "OUT!")
    assert not game.state.thief_active and not game.bit("STILL", "OVISON")
    assert game.execute("hello thief") == "I can't see any thief here."
    game.insert("THIEF", "R:LROOM")
    assert game.execute("hello thief").startswith("The thief, being temporarily incapacitated")
    game.state.thief_room = "LROOM"
    game.perform("ROBBER-FUNCTION", "IN!")
    assert game.state.thief_active and game.bit("STILL", "OVISON")
    assert game.flush().endswith("scrambles away from you.\n")


def test_entering_the_treasure_room_brings_the_thief() -> None:
    game = at("TREAS")
    game.set_flag("ALWAYS-LIT", True)
    for treasure in ("COIN", "EGG"):
        game.remove(treasure)
        game.insert(treasure, "R:TREAS")
    game.apply_room_action("TREAS", "GO-IN")
    out = game.flush()
    assert out.startswith("You hear a scream of anguish as you violate the robber's hideaway. \n")
    assert "The thief gestures mysteriously, and the treasures in the room\nsuddenly vanish." in out
    assert game.holder_of("THIEF") == "R:TREAS" and game.bit("THIEF", "FIGHTBIT")
    assert game.state.thief_room == "TREAS"
    assert not game.bit("COIN", "OVISON") and game.bit("CHALI", "OVISON")


def test_the_chalice_is_guarded() -> None:
    game = at("TREAS")
    game.set_flag("ALWAYS-LIT", True)
    game.apply_room_action("TREAS", "GO-IN")
    game.flush()
    assert game.execute("take chalice").startswith(
        "Realizing just in time that you'd be stabbed in the back"
    )
    assert game.holder_of("CHALI") == "R:TREAS"


def test_the_words_between_the_temple_and_the_treasure_room() -> None:
    game = at("TEMP1")
    game.set_flag("ALWAYS-LIT", True)
    game.state.thief_active = False  # or he would be waiting for you
    assert game.execute("treasure").startswith("Treasure Room\n")
    assert game.state.location == "TREAS"
    assert game.execute("temple").startswith("Temple\n")
    assert game.execute("temple") == "Nothing happens."
