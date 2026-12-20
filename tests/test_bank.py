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


def string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def test_the_tellers_rooms() -> None:
    game = at("BKTW")
    assert game.execute("look").endswith(
        "On the west side of room, above an open door, is a sign reading \n\n"
        "\t\tBANK PERSONNEL ONLY\n"
    )
    assert "On the east side of room" in at("BKTE").execute("look")


def test_the_alarm_keeps_the_money_in() -> None:
    game = at("BKBOX")
    give(game, "BILLS")
    assert (
        game.execute("west")
        == "An alarm rings briefly and an invisible force prevents your leaving."
    )
    game.remove("BILLS")
    game.insert("BILLS", "O:SACK")
    game.insert("SACK", PLAYER)
    assert game.execute("east").startswith("An alarm rings")
    game.remove("SACK")
    game.remove("BILLS")
    game.insert("BILLS", "R:BKBOX")
    assert game.execute("east").startswith("East Teller's Room")


def test_the_bills() -> None:
    game = at("BKVAU")
    assert not game.flag("BANK-SOLVE")
    assert game.execute("eat bills").endswith("Talk about eating rich foods!")
    assert game.flag("BANK-SOLVE")


def test_the_curtain_passes_you_and_things_through() -> None:
    game = at("BKBOX")
    game.state.scol_room = "BKVW"
    give(game, "LAMP")
    game.set_bit("LAMP", "ONBIT")
    assert game.execute("touch curtain") == "As you try, your hand seems to go through it."
    assert game.execute("enter curtain").startswith(
        "You feel somewhat disoriented as you pass through..."
    )
    assert game.state.location == "BKVW" and game.state.scol_active == "BKVW"
    assert game.state.clocks["SCLIN"].tick == 5
    out = game.execute("through east wall")
    assert out.startswith("You feel somewhat disoriented as you pass through...")
    assert game.state.location == "BKBOX" and game.state.scol_room == "BKVE"
    assert game.fromdir == "EAST"


def test_a_thrown_object_goes_through() -> None:
    game = at("BKBOX")
    game.state.scol_room = "BKVE"
    give(game, "KNIFE")
    assert game.execute("throw knife at curtain") == (
        "The curtain dims slightly as the knife passes through."
    )
    assert game.holder_of("KNIFE") == "R:BKVE" and game.state.scol_room is None
    assert game.execute("enter curtain") == "You can't go more than part way through the curtain."


def test_walls_are_solid_unless_the_curtain_is_active() -> None:
    game = at("BKVW")
    assert game.execute("enter east wall") == (
        "You hit your head against the eastern wall as you attempt this feat."
    )


def test_the_vault_alarm() -> None:
    game = at("BKBOX")
    game.state.scol_room = "BKVAU"
    game.execute("enter curtain")
    assert game.state.location == "BKVAU"
    game.state.clocks["SCLIN"].tick = 1
    out = game.execute("wait")
    assert string(game, "ALARM-VOICE") in out and game.state.deaths == 1
    assert game.state.scol_active == "FCHMP"


def test_the_gnome_of_zurich() -> None:
    game = at("BKBOX")
    game.state.scol_room = "BKTWI"
    game.execute("enter curtain")
    game.state.clocks["SCLIN"].tick = 1
    game.execute("wait")
    assert game.flag("ZGNOME-FLAG") and game.state.clocks["ZGNIN"].tick == 4
    game.state.clocks["ZGNIN"].tick = 1
    out = game.execute("wait")
    assert string(game, "ZGNOME-DESC") in out and game.holder_of("ZGNOM") == "R:BKTWI"
    assert game.state.clocks["ZGLIN"].tick == 11
    assert game.execute("examine gnome") == "The gnome appears increasingly impatient."
    give(game, "EMERA")
    out = game.execute("give emerald to gnome")
    assert out.startswith("The gnome carefully places the large emerald in the\ndeposit box.")
    assert game.state.location == "BKENT" and game.holder_of("ZGNOM") is None


def test_the_gnome_dislikes_junk_and_leaves() -> None:
    game = at("BKTWI")
    game.insert("ZGNOM", "R:BKTWI")
    give(game, "LAMP")
    out = game.execute("give lamp to gnome")
    assert out == string(game, "ZGNOME-POP") and game.holder_of("LAMP") is None
    game.clock_int("ZGLIN", 1)
    assert string(game, "ZGNOME-BYE") in game.execute("wait")
    assert game.holder_of("ZGNOM") is None
