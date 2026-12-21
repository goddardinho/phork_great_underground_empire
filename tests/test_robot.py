from __future__ import annotations

import pytest

from phork.engine import Game
from phork.engine.registry import MissingAction
from phork.model import PLAYER
from tests.helpers import make_game


def at(room: str, with_robot: bool = True) -> Game:
    game = make_game()
    game.state.location = room
    game.set_flag("ALWAYS-LIT", True)
    game.state.thief_active = False
    if with_robot:
        game.remove("ROBOT")
        game.insert("ROBOT", f"R:{room}")
    return game


def string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def test_the_robot_obeys_the_verbs_it_knows() -> None:
    game = at("MAGNE")
    assert game.execute('tell robot "east"') == '"Whirr, buzz, click!"\nDone.'
    assert game.holder_of("ROBOT") == "R:CMACH" and game.state.location == "MAGNE"


def test_the_robot_refuses_the_rest() -> None:
    game = at("MAGNE")
    assert game.execute('tell robot "yell"') == (
        '"I am only a stupid robot and cannot perform that command."'
    )
    assert game.execute('tell robot "eat paper"').endswith(
        '"I am sorry but that action is difficult for a being with no mouth."'
    )
    assert game.execute('tell robot "read paper"') == (
        '"My vision is not sufficiently acute to read such small type."'
    )


def test_the_robot_carries_what_it_is_given() -> None:
    game = at("MAGNE")
    game.remove("LAMP")
    game.state.contents[PLAYER] = ["LAMP"]
    assert game.execute("give lamp to robot") == (
        "The robot gladly takes the lamp\nand nods his head-like appendage in thanks."
    )
    assert game.contents_of("A:ROBOT") == ["LAMP"] and game.contents_of(PLAYER) == []
    assert "The robot is carrying:\nA lamp" in game.execute("look")


def test_the_robots_own_inventory() -> None:
    game = at("MAGNE")
    game.insert("LAMP", "A:ROBOT")
    game.remove("RBTLB")
    game.insert("RBTLB", "R:MAGNE")
    out = game.execute('tell robot "take paper"')
    assert out == '"Whirr, buzz, click!"\nTaken.'
    assert game.contents_of("A:ROBOT") == ["RBTLB", "LAMP"]
    assert game.contents_of(PLAYER) == []


def test_only_the_robot_pushes_the_buttons() -> None:
    game = at("CMACH")
    assert game.execute('tell robot "push square button"') == (
        '"Whirr, buzz, click!"\nThe whirring increases in intensity slightly.'
    )
    assert game.flag("CAROUSEL-ZOOM")
    assert game.execute('tell robot "push square button"').endswith("Nothing seems to happen.")
    assert game.execute('tell robot "push round button"').endswith(
        "The whirring decreases in intensity slightly."
    )
    assert game.execute('tell robot "push triangular button"').endswith(
        "A dull thump is heard in the distance."
    )
    assert game.flag("CAROUSEL-FLIP")
    assert game.execute("push square button").startswith(
        "There is a giant spark and you are fried to a crisp."
    )
    assert game.state.deaths == 1


def test_the_spinning_magnet_room_fries_the_robot() -> None:
    game = at("CMACH")
    game.execute('tell robot "push triangular button"')
    game.execute('tell robot "push square button"')
    game.remove("ROBOT")
    game.insert("ROBOT", "R:CMACH")
    out = game.execute('tell robot "west"')
    assert string(game, "SPINROBOT") in out and "The robot has died." in out
    assert game.holder_of("ROBOT") is None and game.state.deaths == 0


def test_the_cage_traps_you_and_the_robot_frees_you() -> None:
    game = at("CAGER")
    out = game.execute("take sphere")
    assert out == string(game, "CAGESTR")
    assert game.state.location == "CAGED" and game.holder_of("ROBOT") == "R:CAGED"
    assert game.state.clocks["SPHIN"].tick == 9
    out = game.execute('tell robot "raise cage"')
    assert out == "The cage shakes and is hurled across the room."
    assert game.state.location == "CAGER" and game.holder_of("ROBOT") == "R:CAGER"
    assert game.flag("CAGE-SOLVE") and not game.state.clocks["SPHIN"].enabled
    assert game.execute("take sphere") == "Taken."


def test_the_gas_kills_you_if_nobody_frees_you() -> None:
    game = at("CAGER")
    game.execute("take sphere")
    game.state.clocks["SPHIN"].tick = 1
    out = game.execute("wait")
    assert string(game, "POISON") in out and game.state.deaths == 1


def test_taking_the_sphere_alone_is_fatal() -> None:
    game = at("CAGER", with_robot=False)
    out = game.execute("take sphere")
    assert out.startswith(string(game, "CAGESTR") + "\n" + string(game, "POISON"))
    assert game.state.deaths == 1


def test_the_robot_is_crushed_by_the_cage() -> None:
    game = at("CAGER")
    out = game.execute('tell robot "take sphere"')
    assert string(game, "ROBOT-CRUSH") in out and "The robot has died." in out
    assert game.holder_of("ROBOT") is None and game.holder_of("RCAGE") == "R:CAGER"
    assert game.state.deaths == 0


def test_attacking_the_robot() -> None:
    game = at("MAGNE")
    game.remove("LAMP")
    game.state.contents[PLAYER] = ["LAMP"]
    out = game.execute("throw lamp at robot")
    assert out.startswith(string(game, "ROBOTDIE"))
    assert game.holder_of("ROBOT") is None


def test_the_looking_glass_of_the_sphere_is_not_ported() -> None:
    game = at("CAGER", with_robot=False)
    game.set_flag("CAGE-SOLVE", True)
    game.set_bit("SPHER", "TAKEBIT")
    with pytest.raises(MissingAction, match="PALANTIR"):
        game.execute("look in sphere")
