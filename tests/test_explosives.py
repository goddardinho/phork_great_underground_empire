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


def fused_brick(game: Game, holder: str) -> None:
    game.remove("BRICK")
    game.insert("BRICK", holder)
    game.remove("FUSE")
    game.insert("FUSE", "O:BRICK")


def test_burning_the_brick_is_fatal() -> None:
    game = at("ATTIC")
    give(game, "LAMP")
    flame(game, "LAMP")
    out = game.execute("burn brick with lamp")
    assert out.startswith("Now you've done it.  It seems that the brick has other properties\n")
    assert game.state.deaths == 1 and game.holder_of("BRICK") is None


def test_the_burning_fuse_blows_up_the_brick_where_you_stand() -> None:
    game = at("ATTIC")
    fused_brick(game, "R:ATTIC")
    give(game, "LAMP")
    flame(game, "LAMP")
    assert game.execute("burn fuse with lamp") == "The wire starts to burn."
    assert game.state.clocks["FUSIN"].tick == 1
    out = game.execute("wait")
    assert "Now you've done it." in out and game.state.deaths == 1
    assert game.room_bit("ATTIC", "RMUNGBIT") and game.holder_of("FUSE") is None
    assert game.state.location != "ATTIC"
    here = game.state.location
    game.flush()
    # GOTO returns TELL's value: the player stays and the caller describes where they are
    assert game.goto("ATTIC") is True and game.state.location == here
    assert game.flush() == "The way is blocked by debris from an explosion.\n"


def test_a_fuse_that_burns_alone_burns_into_nothingness() -> None:
    game = at("STREA")
    game.perform("FUSE-FUNCTION", "C-INT")
    assert game.flush() == "The wire rapidly burns into nothingness.\n"
    assert game.holder_of("FUSE") is None


def test_an_explosion_in_another_room_collapses_it_later() -> None:
    game = at("WHOUS")
    fused_brick(game, "R:LROOM")
    game.remove("COIN")
    game.insert("COIN", "O:TCASE")
    game.perform("FUSE-FUNCTION", "C-INT")
    assert game.flush() == "There is an explosion nearby.\n"
    assert game.state.munged_room == "LROOM" and game.state.clocks["SAFIN"].tick == 5
    assert game.contents_of("O:TCASE") == [] and game.holder_of("COIN") is None
    assert not game.bit("LAMP", "OVISON") and game.holder_of("BRICK") is None
    game.perform("SAFE-MUNG", "C-INT")
    assert game.flush().startswith("You may recall that recent explosion.")
    assert game.room_bit("LROOM", "RMUNGBIT")


def test_a_room_that_collapses_with_you_in_it() -> None:
    game = at("CYCLO")
    game.state.munged_room = "CYCLO"
    game.perform("SAFE-MUNG", "C-INT")
    out = game.flush()
    assert out.startswith("The room trembles and 50,000 pounds of rock fall on you")
    game = at("EHOUS")
    game.state.munged_room = "EHOUS"
    game.set_room_bit("EHOUS", "RHOUSEBIT")
    game.perform("SAFE-MUNG", "C-INT")
    assert game.flush().startswith("The house shakes, and the ceiling of the room")


def test_blowing_the_safe() -> None:
    game = at("WHOUS")
    fused_brick(game, "O:SSLOT")
    game.perform("FUSE-FUNCTION", "C-INT")
    assert game.flush() == "There is an explosion nearby.\n"
    assert (
        game.flag("SAFE-FLAG") and game.bit("SAFE", "OPENBIT") and not game.bit("SSLOT", "OVISON")
    )
    assert game.state.munged_room == "SAFE"
    game.perform("SAFE-MUNG", "C-INT")
    assert game.state.clocks["LEDIN"].tick == 8


def test_the_safe_room_and_box() -> None:
    game = at("SAFE")
    assert "Imbedded in the far wall, there is a rusty old box." in game.execute("look")
    assert game.execute("open box") == "The box is rusted and will not open."
    assert game.execute("close box") == "The box is not open, chomper!"
    assert game.execute("take box") == "The box is imbedded in the wall."
    game.set_flag("SAFE-FLAG", True)
    assert "On the far wall is a rusty box, whose door has been blown off." in game.execute("look")
    assert game.execute("open box") == "The box has no door!"


def test_the_ledge_collapses() -> None:
    game = at("WHOUS")
    game.perform("LEDGE-MUNG", "C-INT")
    assert game.flush() == "The ledge collapses, giving you a narrow escape.\n"
    assert game.room_bit("LEDG4", "RMUNGBIT")
    game = at("LEDG4")
    game.perform("LEDGE-MUNG", "C-INT")
    assert game.flush().startswith("The force of the explosion has caused the ledge to collapse")
    assert game.state.deaths == 1


def test_the_coal_gas_goes_off_for_a_flame() -> None:
    game = at("BOOM")
    give(game, "CANDL")
    game.clear_bit("CANDL", "ONBIT")
    game.apply_room_action("BOOM", "GO-IN")
    assert game.state.deaths == 0
    flame(game, "CANDL")
    game.apply_room_action("BOOM", "GO-IN")
    out = game.flush()
    assert "gas.  I would have thought twice about carrying a pair of candlesin here." in out
    assert "   BOOOOOOOOOOOM      " in out and game.state.deaths == 1


def test_lighting_a_flame_in_the_gas() -> None:
    game = at("BOOM")
    give(game, "MATCH")
    flame(game, "MATCH")
    game.apply_room_action("BOOM", "LIGHT")
    assert "Fortunately, there is justice in the world." in game.flush()


def test_the_bat_carries_you_off_unless_you_have_garlic() -> None:
    game = at("BATS")
    game.apply_room_action("BATS", "GO-IN")
    assert game.flush().startswith("A deranged giant vampire bat (a reject from WUMPUS)")
    assert game.state.location in game.world.strings["BAT-DROPS"]
    game = at("BATS")
    give(game, "GARLI")
    game.apply_room_action("BATS", "GO-IN")
    assert game.state.location == "BATS"
    assert "obviously deranged and holding his nose." in game.execute("look")
