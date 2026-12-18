from __future__ import annotations

from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import make_game


def at(room: str) -> Game:
    game = make_game()
    game.state.location = room
    game.set_flag("ALWAYS-LIT", True)
    return game


def give(game: Game, *object_ids: str) -> None:
    for object_id in object_ids:
        game.remove(object_id)
    game.state.contents[PLAYER] = [*game.state.contents.get(PLAYER, []), *object_ids]


def test_the_deflated_boat_is_inflated_with_the_pump_only() -> None:
    game = at("DOCK")
    give(game, "PUMP")
    assert game.execute("inflate boat with pump") == "The boat inflates and appears seaworthy."
    assert game.holder_of("RBOAT") == "R:DOCK" and game.holder_of("IBOAT") is None
    assert not game.flag("DEFLATE")
    assert game.execute("inflate boat") == "Inflating it further would probably burst it."


def test_inflating_a_boat_by_hand_or_off_the_ground() -> None:
    game = at("DOCK")
    assert game.execute("inflate boat with lamp") == "I can't see any lamp here."
    give(game, "LAMP")
    assert game.execute("inflate boat with lamp") == "With a lamp?  Surely you jest!"
    assert game.execute("blow in boat") == "You don't have enough lung power to inflate it."
    give(game, "IBOAT", "PUMP")
    assert (
        game.execute("inflate boat with pump") == "The boat must be on the ground to be inflated."
    )


def test_the_inflated_boat_deflates_on_the_ground_only() -> None:
    game = at("DOCK")
    game.remove("IBOAT")
    give(game, "RBOAT")
    assert game.execute("deflate boat") == "The boat must be on the ground to be deflated."
    game.remove("RBOAT")
    game.insert("RBOAT", "R:DOCK")
    assert game.execute("deflate boat") == "The boat deflates."
    assert game.flag("DEFLATE") and game.holder_of("IBOAT") == "R:DOCK"


def test_you_cannot_deflate_the_boat_you_are_in() -> None:
    game = at("DOCK")
    game.remove("IBOAT")
    game.insert("RBOAT", "R:DOCK")
    game.execute("board boat")
    assert game.execute("deflate boat") == "You can't deflate the boat while you're in it."


def test_the_stick_punctures_the_boat() -> None:
    game = at("DOCK")
    game.remove("IBOAT")
    game.insert("RBOAT", "R:DOCK")
    give(game, "STICK")
    assert game.execute("board boat") == "There is a hissing sound and the boat deflates."
    assert game.holder_of("DBOAT") == "R:DOCK" and game.holder_of("RBOAT") is None
    assert game.state.vehicle is None


def test_the_punctured_boat_is_mended_with_putty() -> None:
    game = at("DOCK")
    game.remove("IBOAT")
    game.insert("DBOAT", "R:DOCK")
    give(game, "PUTTY", "LAMP", "PUMP")
    assert game.execute("inflate boat with pump") == (
        "This boat will not inflate since some moron put a hole in it."
    )
    assert game.execute("plug boat with lamp") == "With a lamp?"
    assert game.execute("plug boat with putty") == "Well done.  The boat is repaired."
    assert game.holder_of("IBOAT") == "R:DOCK" and game.holder_of("DBOAT") is None

    game = at("DOCK")
    game.remove("IBOAT")
    give(game, "DBOAT", "PUTTY")
    game.execute("plug boat with putty")
    assert game.holder_of("IBOAT") == PLAYER and game.holder_of("DBOAT") is None


def test_the_barrel_from_inside() -> None:
    game = at("LROOM")
    game.insert("BARRE", "R:LROOM")
    give(game, "LAMP")
    assert game.execute("board barrel") == "You are now in the wooden barrel."
    assert game.execute("walk north") == "You cannot move the barrel."
    assert game.state.location == "LROOM"
    assert game.execute("look") == (
        "You are inside a barrel.  Congratulations.  Etched into the side of the\n"
        "barrel is the word 'Geronimo!'.  From your position, you cannot see \n"
        "the falls."
    )
    assert game.execute("burn barrel with lamp") == "The barrel is damp and cannot be burned."
    assert game.execute("take barrel") in game.world.strings["YUKS"]


def test_the_bucket_rises_when_filled_and_sinks_when_emptied() -> None:
    game = at("BWELL")
    assert game.execute("board bucket") == "You are now in the wooden bucket."
    game.remove("WATER")
    game.insert("WATER", "O:BUCKE")
    out = game.execute("wait")
    assert "The bucket rises and comes to a stop.\nTop of Well" in out
    assert game.state.location == "TWELL" and game.holder_of("BUCKE") == "R:TWELL"
    assert game.flag("BUCKET-TOP") and game.state.clocks["BCKIN"].tick > 0
    # the water leaks away when the event fires, and the bucket goes back down
    game.perform("BUCKET", "C-INT")
    assert game.holder_of("WATER") is None
    assert "The bucket descends and comes to a stop.\nCircular Room" in game.execute("wait")
    assert game.state.location == "BWELL" and not game.flag("BUCKET-TOP")


def test_the_bucket_will_not_burn_and_kicking_it_kills() -> None:
    game = at("BWELL")
    give(game, "LAMP")
    game.set_bit("LAMP", "FLAMEBIT")
    game.set_bit("LAMP", "ONBIT")
    assert game.execute("burn bucket with lamp") == "The bucket is fireproof, and won't burn."
    assert game.execute("kick bucket").startswith("If you insist.")
    assert game.state.deaths == 1
