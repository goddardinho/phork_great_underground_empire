from __future__ import annotations

from phork.engine import Game
from phork.model import PLAYER, State
from tests.helpers import make_game


def at(room: str, *carried: str, mloc: str = "MRB", mdir: int = 270) -> Game:
    game = make_game()
    game.state.location = room
    game.state.thief_active = False
    game.set_flag("END-GAME", True)
    game.state.mloc, game.state.mdir = mloc, mdir
    for object_id in carried:
        game.remove(object_id)
    game.state.contents[PLAYER] = list(carried)
    return game


def test_the_hallway_shows_the_box_to_the_north() -> None:
    game = at("MRA")
    out = game.execute("look")
    assert out.startswith("Hallway\nThis is a part of the long hallway.")
    assert (
        "A passage enters from the south.\nA large mirror fills the north side of the hallway."
        in out
    )
    game.state.mloc = "MRC"
    assert game.execute("look").endswith(
        "A passage enters from the south.\nThe corridor continues north."
    )


def test_a_box_lying_along_the_hall_is_a_wall_of_small_hallways() -> None:
    game = at("MRA", mdir=0)
    out = game.execute("look")
    assert (
        "The north side of the room is divided by a wooden wall into small\n"
        "hallways to the northeast and northwest." in out
    )


def test_the_ends_of_the_hall_say_where_it_goes_on() -> None:
    game = at("MRD")
    out = game.execute("look")
    assert "Somewhat to the south, identical stone statues face each other from" in out
    assert out.endswith("The corridor continues north.")
    game = at("MRC", mloc="MRA")
    out = game.execute("look")
    assert "Somewhat to the north, identical stone statues" in out
    assert out.endswith("The corridor continues south.")


def test_you_cannot_walk_through_the_box() -> None:
    game = at("MRA")
    assert (
        game.execute("north")
        == "There is a large mirror blocking your way.\nThere is a wall there."
    )
    game.state.mdir = 0
    assert game.execute("north").startswith("There is a wooden wall blocking your way.")
    game.state.mdir = 90
    out = game.execute("north")
    assert out.startswith("There is a large mirror blocking your way.")
    game.state.mr2 = False
    assert game.execute("north").startswith("There is a large broken mirror blocking your way.")
    game = at("MRB", mloc="MRC")
    game.state.location = "MRC"
    game.state.mloc = "MRB"
    assert game.execute("south").startswith("There is a large mirror blocking your way.")


def test_the_way_is_clear_where_the_box_is_not() -> None:
    game = at("MRA", mloc="MRC")
    assert game.execute("north").startswith("Hallway")
    assert game.state.location == "MRB"


def test_the_diagonals_lead_beside_a_box_that_lies_along_the_hall() -> None:
    game = at("MRA", mdir=0)
    game.execute("ne")
    assert game.state.location == "MRBE"
    game = at("MRA", mdir=180)
    game.execute("nw")
    assert game.state.location == "MRBW"


def test_a_narrow_room_beside_the_box() -> None:
    game = at("MRBE", mdir=180)
    out = game.execute("look")
    assert out.startswith(
        "Narrow Room\nYou are in a narrow room, whose west wall is a large mirror."
    )
    assert out.endswith(
        "The opposite wall is solid rock.\nTo the north and south are large hallways."
    )
    game.state.mr1 = False
    assert "wooden panel\nwhich once contained a mirror." in game.execute("look")
    game.set_flag("MIRROR-OPEN", True)
    assert "The panel has been opened outward." in game.execute("look")


def test_the_guardians_kill() -> None:
    game = at("MRC", mloc="MRG", mdir=0)
    game.execute("north")
    assert game.state.deaths == 0
    game = at("MRC", mloc="MRG", mdir=0)
    out = game.execute("ne")
    assert out.startswith("Narrow Room\nThe Guardians awake, and in perfect unison")
    assert game.finished
    game = at("MRDE")
    game.apply_room_action("MRDE", "GO-IN")
    assert game.finished
    game = at("MRC", "SWORD")
    assert game.apply_room_action("MRG", "HELLO")
    assert "The statues are impassive." in game.flush()


def test_the_mirror_and_its_panel() -> None:
    game = at("MRA", "SWORD")
    assert game.execute("look in mirror") == "A disheveled adventurer stares back at you."
    assert game.execute("push mirror").startswith("The mirror is mounted on a wooden panel")
    assert game.execute("open mirror") == "I don't see a way to open the mirror here."
    assert game.execute("push panel") == (
        "The wooden panel moves slightly inward as you push, and back out\nwhen you let go."
    )
    assert game.execute("break panel with sword") == (
        "To break the panel you would have to break the mirror first."
    )


def test_breaking_the_mirror() -> None:
    game = at("MRA", "SWORD")
    assert game.execute("poke mirror with sword") == (
        "The mirror breaks, revealing a wooden panel behind it."
    )
    assert not game.state.mr1
    assert game.execute("poke mirror with sword") == "The mirror has already been broken."
    assert game.execute("poke panel with sword") == "The panel is not that easily destroyed."
    assert game.execute("look in mirror") == "A disheveled adventurer stares back at you."
    game.state.mr2 = False
    assert game.execute("push mirror") == "Shards of a broken mirror are dangerous to play with."
    assert game.execute("look in mirror") == "The mirror is broken into little pieces."


def test_no_mirror_where_there_is_none() -> None:
    game = at("MRA", mloc="MRC")
    assert game.execute("look in mirror") == "I see no mirror here."
    assert game.execute("push panel") == "I can't see a panel here."


def test_the_beam_and_the_button() -> None:
    game = at("MREYE", "SWORD")
    assert game.execute("take beam") == "No doubt you have a bottle of moonbeams as well."
    game.state.location = "MRANT"
    assert game.execute("push button") == "The button becomes depressed.\nThe button pops back out."
    game.state.location = "MREYE"
    assert game.execute("put sword in beam") == (
        "The beam is now interrupted by a sword lying on the floor."
    )
    game.perform_verb("POKE", "RBEAM", "SWORD")
    assert "The sword already breaks the beam." in game.flush()
    assert (
        "The beam is stopped halfway across the\nroom by a sword lying on the floor."
        in game.execute("look")
    )
    game.state.location = "MRANT"
    assert game.execute("push button") == "The button becomes depressed."
    assert game.flag("MIRROR-OPEN") and game.flag("MRSWPUSH")
    assert game.execute("push button") == "The button is already depressed."
    assert game.state.clocks["MRINT"].tick == 5  # seven, less a move for each push


def test_the_mirror_swings_shut_again() -> None:
    game = at("MRANT")
    game.set_flag("MIRROR-OPEN", True)
    game.set_flag("MRSWPUSH", True)
    game.clock_int("MRINT", 1, enable=True)
    assert "The button pops back to its original position." in game.execute("wait")
    assert not game.flag("MIRROR-OPEN")
    game = at("MRA")
    game.set_flag("MIRROR-OPEN", True)
    game.clock_int("MRINT", 1, enable=True)
    assert "The mirror quietly swings shut." in game.execute("wait")


def test_poking_the_beam() -> None:
    game = at("MREYE", "SWORD", "LAMP")
    assert game.execute("poke beam with lamp") == (
        "The beam is now interrupted by a lamp lying on the floor."
    )
    assert game.holder_of("LAMP") == "R:MREYE"
    game = at("MREYE")
    game.insert("SWORD", "R:MRA")
    assert game.execute("poke beam with sword") == "I can't see any sword here."


def test_going_into_the_box() -> None:
    game = at("MRA")
    assert game.execute("enter") == "The panel is closed.\nThere is a wall there."
    game.set_flag("MIRROR-OPEN", True)
    assert game.execute("enter").startswith(
        "Inside Mirror\nYou are inside a rectangular box of wood"
    )
    game = at("MRB")
    assert game.execute("enter").startswith("The structure blocks your way.")


def test_the_inside_of_the_box() -> None:
    game = at("INMIR")
    out = game.execute("look")
    assert "The pole has been dropped\ninto a hole carved in the stone floor." in out
    assert out.endswith("The arrow and\nT-bar are pointing west.")
    game.state.poleup = 2
    assert "has been lifted out\nof a hole carved in the stone floor." in game.execute("look")
    game.state.mloc, game.state.mdir = "MRC", 0
    assert "is positioned above\nthe stone channel in the floor." in game.execute("look")
    game.state.poleup = 0
    assert "has been dropped\ninto the stone channel incised in the floor." in game.execute("look")
    game.state.mdir = 135
    out = game.execute("look")
    assert "is resting on the\nstone floor." in out and out.endswith("pointing southeast.")


def test_leaving_the_box() -> None:
    game = at("INMIR")
    game.set_flag("MIRROR-OPEN", True)
    assert game.execute("exit").startswith("Hallway")
    assert game.state.location == "MRA"
    game = at("INMIR", mdir=0)
    game.set_flag("MIRROR-OPEN", True)
    game.execute("exit")
    assert game.state.location == "MRBW"
    game = at("INMIR")
    assert game.execute("exit") == "There is a wall there."


def test_leaving_by_the_pine_door() -> None:
    game = at("INMIR", mdir=0)
    game.set_flag("WOOD-OPEN", True)
    out = game.execute("exit")
    assert out.startswith("As you leave, the door swings shut.")
    assert not game.flag("WOOD-OPEN")
    assert game.state.location == "MRA"


def test_turning_the_box_needs_the_pole_out_of_its_hole() -> None:
    game = at("INMIR")
    assert game.execute("push red panel") == "The structure shakes slightly but doesn't move."
    game.state.mdir = 0
    assert game.execute("push red panel") == "The short pole prevents the structure from rotating."
    game = at("INMIR")
    game.state.poleup = 2
    out = game.execute("push red panel")
    assert (
        out == "The structure rotates clockwise.\n"
        "The arrow on the compass rose now indicates northwest."
    )
    assert game.state.mdir == 315
    out = game.execute("push black panel")
    assert out.startswith("The structure rotates counterclockwise.")
    assert game.state.mdir == 270
    game.set_flag("WOOD-OPEN", True)
    assert game.execute("push yellow panel").endswith("The pine wall closes quietly.")


def test_turning_the_box_over_the_guardians_is_fatal() -> None:
    game = at("INMIR", mloc="MRG")
    game.state.poleup = 2
    out = game.execute("push red panel")
    assert out.startswith("The movement of the structure alerts the Guardians.")
    assert game.finished


def test_sliding_the_box_along_the_channel() -> None:
    game = at("INMIR", mloc="MRB", mdir=0)
    assert game.execute("push mahogany wall") == (
        "The structure slides north and stops over another compass rose."
    )
    assert game.state.mloc == "MRC"
    game.state.mdir = 180
    assert game.execute("push mahogany wall") == (
        "The structure slides south and stops over another compass rose."
    )
    assert game.state.mloc == "MRB"
    game.state.poleup = 2
    game.state.mdir = 0
    assert game.execute("push mahogany wall").startswith("The structure wobbles north")


def test_the_box_stops_at_the_ends_of_the_channel() -> None:
    game = at("INMIR", mloc="MRD", mdir=0)
    assert game.execute("push mahogany wall") == (
        "The structure has reached the end of the stone channel and won't\nbudge."
    )
    game = at("INMIR", mloc="MRA", mdir=180)
    assert game.execute("push mahogany wall").startswith("The structure has reached the end")
    game = at("INMIR")
    assert game.execute("push mahogany wall") == (
        "The structure rocks back and forth slightly but doesn't move."
    )


def test_the_guardians_notice_a_box_that_is_not_what_it_seems() -> None:
    game = at("INMIR", mloc="MRC", mdir=0)
    game.state.mr1 = False
    out = game.execute("push mahogany wall")
    assert "A Guardian notices a wooden structure creeping by" in out
    assert game.finished
    game = at("INMIR", mloc="MRC", mdir=0)
    game.set_flag("MIRROR-OPEN", True)
    assert "A Guardian notices the open side" in game.execute("push mahogany wall")
    game = at("INMIR", mloc="MRC", mdir=0)
    game.state.poleup = 1
    assert "wobbles as it moves, alerting the Guardians" in game.execute("push mahogany wall")
    game = at("INMIR", mloc="MRC", mdir=0)
    game.execute("push mahogany wall")
    assert not game.finished and game.state.mloc == "MRG"


def test_the_pine_door() -> None:
    game = at("INMIR", mdir=0)
    assert game.execute("push pine wall") == "The pine wall swings open."
    assert game.flag("WOOD-OPEN") and game.state.clocks["PININ"].tick == 4
    game.state.clocks["PININ"].tick = 1
    assert "The pine wall closes quietly." in game.execute("wait")
    game = at("INMIR", mloc="MRG", mdir=0)
    assert "field of view of the Guardians" in game.execute("push pine wall")
    assert game.finished


def test_the_short_pole() -> None:
    game = at("INMIR")
    assert game.execute("lower short pole") == "The pole cannot be lowered further."
    assert game.execute("raise short pole") == "The pole is now slightly above the floor."
    assert game.execute("raise short pole") == "The pole cannot be raised further."
    assert game.execute("lower short pole") == "The pole is lowered into the stone hole."
    game.state.poleup = 2
    game.state.mdir = 0
    assert game.execute("lower short pole") == "The pole is lowered into the channel."
    game.state.poleup = 2
    game.state.mdir = 90
    assert game.execute("lower short pole") == "The pole now rests on the stone floor."
    assert game.execute("lower short pole") == "The pole is already resting on the floor."


def test_the_wall_of_a_box_lying_along_the_hall_cannot_be_pushed() -> None:
    game = at("MRA", mdir=0)
    assert game.execute("push wall") == "The structure won't budge."
    game.state.mdir = 270
    assert game.execute("push wall") == "Pushing the wall doesn't appear worthwhile."
    game = at("FORE1")
    assert game.execute("push wall") == "I can't see any wall here."


def test_the_sword_glows_near_the_guardians() -> None:
    game = at("MRC", "SWORD", "LAMP", mloc="MRB")
    game.state.sword_demon = True
    game.set_bit("LAMP", "ONBIT")
    assert "Your sword is glowing with a faint blue glow." in game.execute("wait")
    game.state.mloc = "MRG"
    game.state.location = "MRB"
    game.execute("wait")


def test_the_box_survives_a_save() -> None:
    game = at("INMIR")
    game.state.mloc, game.state.mdir, game.state.poleup = "MRC", 45, 1
    game.state.mr1 = False
    game.state.questions, game.state.nqatt = [3, 1, 4], 2
    restored = State.from_dict(game.state.to_dict())
    assert (restored.mloc, restored.mdir, restored.poleup, restored.mr1) == ("MRC", 45, 1, False)
    assert (restored.questions, restored.nqatt) == ([3, 1, 4], 2)
