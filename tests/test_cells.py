from __future__ import annotations

from phork.actions.cells import cell_move
from phork.engine import Game
from phork.model import PLAYER, State
from tests.helpers import ScriptedRandom, make_game


def at(room: str, *carried: str, follow: bool = False) -> Game:
    game = make_game()
    game.state.location = room
    game.state.thief_active = False
    game.set_flag("END-GAME", True)
    for object_id in carried:
        game.remove(object_id)
    game.state.contents[PLAYER] = list(carried)
    if follow:
        game.set_bit("QDOOR", "OPENBIT")
        game.apply_room_action("BDOOR", "GO-IN")
    return game


def put_master(game: Game, room: str) -> None:
    game.remove("MASTE")
    game.insert("MASTE", f"R:{room}")


def test_the_narrow_corridor_and_its_door() -> None:
    game = at("BDOOR")
    out = game.execute("look")
    assert "The door is closed.\nThe dungeon master is quietly leaning on his staff here." in out
    assert not game.state.clocks["FOLIN"].enabled
    game.apply_room_action("BDOOR", "GO-IN")
    assert game.state.clocks["FOLIN"].enabled and game.state.clocks["FOLIN"].tick == -1
    game.set_bit("QDOOR", "OPENBIT")
    assert "The door is open." in game.execute("look")


def test_the_master_says_nothing_behind_a_shut_door() -> None:
    game = at("BDOOR")
    assert game.execute('tell master "follow me"') == "There is no reply."


def test_telling_the_master_to_follow_or_stay() -> None:
    game = at("BDOOR", follow=True)
    assert game.execute('tell master "follow me"') == "The dungeon master answers, 'I will follow.'"
    assert game.state.clocks["FOLIN"].tick == -1
    assert game.execute('tell master "stay"') == "The dungeon master says, 'I will stay.'"
    assert game.state.clocks["FOLIN"].tick == 0
    assert game.execute("stay") == "You will be lost without me."
    assert game.execute("follow") == "Ok."
    assert game.execute("follow master") == "I don't enjoy leading crazies through the dungeon."


def test_what_the_master_will_do() -> None:
    game = at("NCORR", follow=True)
    put_master(game, "NCORR")
    game.state.clocks["FOLIN"].tick = 0
    game.set_bit("CDOOR", "OPENBIT")
    assert game.execute('tell master "south"') == "'I am not permitted to enter the prison cell.'"
    assert game.execute('tell master "east"') == "'I prefer to stay where I am, thank you.'"
    assert game.execute('tell master "close door"').startswith("'If you wish,' he replies.\n")
    assert not game.bit("CDOOR", "OPENBIT")
    assert game.execute('tell master "yell"') == "'I cannot perform that action for you.'"
    game.state.location = "SCORR"
    put_master(game, "SCORR")
    assert game.execute('tell master "north"') == "'I am not permitted to enter the prison cell.'"


def test_the_master_follows_except_into_the_cells() -> None:
    game = at("BDOOR", follow=True)
    game.execute('tell master "follow me"')
    assert game.execute("north").endswith("The dungeon master follows you.")
    assert game.holder_of("MASTE") == "R:SCORR"
    assert game.execute("west").endswith("The dungeon master follows you.")
    game.state.location = "PARAP"  # not a way out of where he is
    assert "The dungeon master catches up to you." in game.execute("wait")
    game.state.location = "NCORR"
    game.set_bit("CDOOR", "OPENBIT")
    game.execute("wait")
    assert game.execute("south").endswith("You notice that the dungeon master does not follow.")
    assert game.execute("wait") == "Time passes..."
    assert game.holder_of("MASTE") == "R:NCORR"


def test_hitting_or_carrying_the_master() -> None:
    game = at("BDOOR", "SWORD")
    assert game.execute("take master") == (
        "'I'm willing to accompany you, but not ride in your pocket!'"
    )
    assert "he raises\nhis staff" in game.execute("attack master with sword")
    assert game.finished


def test_the_master_is_not_in_the_cells() -> None:
    for room in ("PCELL", "NCELL"):
        game = at(room, "SWORD")
        assert game.execute("attack master with sword") == "He is not here."
        assert game.execute('tell master "stay"') == "He can't hear you."


def test_the_corridors_are_described() -> None:
    game = at("NCORR")
    assert game.execute("look").endswith("window barred with iron.  The door is closed.")
    game.set_bit("CDOOR", "OPENBIT")
    assert game.execute("look").endswith("The door is open.")
    game = at("SCORR")
    assert game.execute("look").endswith("leads south at the center of the corridor.")
    game.state.lcell = 4
    assert game.execute("look").endswith("bronze door\nwhich is closed.")


def test_the_dial_and_the_parapet() -> None:
    game = at("PARAP", "LAMP")
    assert game.execute("look").endswith("The indicator points to\nthe number 'one'.")
    assert game.execute("turn dial to five") == "The dial now points to 'five'."
    assert game.state.pnumb == 5
    assert game.execute("look").endswith("the number 'five'.")
    assert game.execute("turn dial to lamp") == "The dial face only contains numbers."
    game.rng = ScriptedRandom([6])
    assert game.execute("spin dial") == "The dial spins and comes to a stop pointing at 'seven'."
    assert game.state.pnumb == 7


def test_the_button_swaps_the_cells() -> None:
    game = at("PARAP")
    game.state.pnumb = 3
    game.insert("LAMP", "R:CELL")
    assert game.execute("push button") == "The button depresses with a slight click, and pops back."
    assert game.state.lcell == 3
    assert game.contents_of("R:CELL") == ["CDOOR", "ODOOR"]
    assert game.contents_of("R:PCELL") == ["LAMP", "LDOOR"]
    assert game.state.cells[0] == ["LAMP"]
    assert not game.bit("ODOOR", "OVISON")
    game.state.pnumb = 1
    game.execute("push button")
    assert game.contents_of("R:CELL") == ["LAMP", "CDOOR", "ODOOR"]
    assert game.contents_of("R:PCELL") == ["LDOOR"]
    assert game.state.cells[2] == []


def test_the_button_closes_the_doors() -> None:
    game = at("PARAP")
    game.set_bit("CDOOR", "OPENBIT")
    game.set_bit("ODOOR", "OPENBIT")
    game.state.pnumb = 2
    assert game.execute("push button").endswith("The cell door is now closed.")
    assert not game.bit("CDOOR", "OPENBIT") and not game.bit("ODOOR", "OPENBIT")


def test_a_cell_carries_you_away_when_the_button_is_pushed() -> None:
    game = at("CELL", "LAMP")
    game.set_flag("ALWAYS-LIT", True)
    game.state.pnumb = 4
    cell_move(game)
    assert game.state.location == "PCELL" and game.state.lcell == 4
    assert game.bit("ODOOR", "OVISON")
    assert "Its wooden door is securely\nfastened" in game.execute("look")
    assert game.execute("exit") == "The door is securely fastened."
    game.state.pnumb = 2
    game.state.location = "CELL"
    cell_move(game)
    assert game.state.location == "NCELL" and game.state.lcell == 2
    assert game.execute("look").endswith("a bronze door which seems to be\nclosed.")


def test_the_master_can_push_the_button_with_you_in_the_cell() -> None:
    game = at("CELL", "LAMP", follow=True)
    game.state.lcell, game.state.pnumb = 4, 5
    game.state.clocks["FOLIN"].tick = 0  # told to stay
    put_master(game, "PARAP")
    out = game.execute('tell master "push button"')
    assert out.startswith("'If you wish,' he replies.\nThe button depresses")
    assert game.state.location == "NCELL" and game.state.lcell == 5
    assert game.holder_of("MASTE") == "R:PARAP"


def test_the_bronze_door() -> None:
    game = at("SCORR")
    assert game.execute("north") == "You can't go that way."
    game.state.lcell = 4
    game.set_bit("ODOOR", "OVISON")
    assert game.execute("north") == "The bronze door is closed."
    assert game.execute("open bronze door") == "The bronze door opens."
    assert game.execute("north").startswith("Prison Cell\n")
    game.state.location = "SCORR"
    assert game.execute("close bronze door") == "The bronze door closes."
    game = at("SCORR")
    game.set_bit("ODOOR", "OVISON")
    assert game.execute("open bronze door") == "I see no bronze door here."


def test_the_way_out_through_the_fourth_cell() -> None:
    game = at("NCELL", "LAMP")
    game.set_bit("ODOOR", "OVISON")
    out = game.execute("open bronze door")
    assert out.startswith("The bronze door opens.\nOn the other side of the door is a narrow")
    out = game.execute("north")
    assert "As you gleefully examine your new-found riches" in out
    assert game.finished
    assert "Your score in the end game is" in out


def test_the_other_cell_doors_are_locked() -> None:
    game = at("PCELL")
    assert game.execute("open door") == "The door is securely fastened."


def test_taking_five_is_a_rest() -> None:
    game = at("PARAP")
    assert game.execute("take five") == "Time passes..."


def test_the_cells_survive_a_save() -> None:
    game = at("PARAP")
    game.state.pnumb = 3
    game.execute("push button")
    restored = State.from_dict(game.state.to_dict())
    assert (restored.lcell, restored.pnumb, restored.fol_flag) == (3, 3, True)
    assert restored.cells == game.state.cells
