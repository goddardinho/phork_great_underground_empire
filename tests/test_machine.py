from __future__ import annotations

from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import FixedRandom, make_game


def at(room: str, lit: bool = True) -> Game:
    game = make_game()
    game.state.location = room
    game.set_flag("ALWAYS-LIT", lit)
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


# ---- the dumbwaiter -------------------------------------------------------------------------


def test_the_baskets_trade_places() -> None:
    game = at("TSHAF")
    assert game.holder_of("TBASK") == "R:TSHAF"
    assert game.execute("raise basket") in game.world.strings["DUMMY"]
    assert game.execute("lower basket") == "The basket is lowered to the bottom of the shaft."
    assert game.holder_of("TBASK") == "R:BSHAF" and game.holder_of("FBASK") == "R:TSHAF"
    assert game.execute("lower basket") in game.world.strings["DUMMY"]
    assert game.execute("raise basket") == "The basket is raised to the top of the shaft."
    assert game.holder_of("TBASK") == "R:TSHAF" and game.holder_of("FBASK") == "R:BSHAF"


def test_the_basket_carries_its_contents_and_the_light() -> None:
    game = at("TSHAF", lit=False)
    game.state.contents["O:TBASK"] = ["LAMP"]
    game.remove("LAMP")
    game.insert("LAMP", "O:TBASK")
    game.set_bit("LAMP", "ONBIT")
    assert game.lit()
    out = game.execute("lower basket")
    assert out == ("The basket is lowered to the bottom of the shaft.\nIt is now pitch black.")
    assert game.holder_of("LAMP") == "O:TBASK"


def test_the_other_basket_and_taking_the_cage() -> None:
    game = at("TSHAF")
    assert game.execute("take basket") == "The cage is securely fastened to the iron chain."
    game.insert("FBASK", "R:TSHAF")
    assert game.execute("take lowered basket") == "The basket is at the other end of the chain."


# ---- the machine ----------------------------------------------------------------------------


def machine_game() -> Game:
    game = at("MACHI")
    give(game, "SCREW")
    return game


def test_the_machine_room_and_its_lid() -> None:
    game = machine_game()
    assert game.execute("look").endswith("front of the machine is a large lid, which is closed.")
    assert game.execute("open lid") == "The lid opens."
    assert game.execute("open lid") in game.world.strings["DUMMY"]
    assert game.execute("look").endswith("front of the machine is a large lid, which is open.")
    assert game.execute("close lid") == "The lid closes."


def test_the_machine_turns_coal_into_a_diamond() -> None:
    game = machine_game()
    give(game, "COAL")
    game.execute("open lid")
    game.execute("put coal in machine")
    assert game.execute("turn switch with screwdriver") == (
        "The machine doesn't seem to want to do anything."
    )
    game.execute("close lid")
    assert game.execute("turn switch with screwdriver") == (
        "The machine comes to life (figuratively) with a dazzling display of\n"
        "colored lights and bizarre noises.  After a few moments, the\n"
        "excitement abates."
    )
    assert game.holder_of("DIAMO") == "O:MACHI" and game.holder_of("COAL") is None
    game.execute("open lid")
    assert game.execute("take diamond") == "Taken."


def test_the_machine_turns_anything_else_into_slag() -> None:
    game = machine_game()
    give(game, "LAMP")
    game.execute("open lid")
    game.execute("put lamp in machine")
    game.execute("close lid")
    game.execute("turn switch with screwdriver")
    assert game.contents_of("O:MACHI") == ["GUNK"]
    game.execute("open lid")
    assert game.execute("take slag") == (
        "The slag turns out to be rather insubstantial, and crumbles into dust\n"
        "at your touch.  It must not have been very valuable."
    )
    assert game.holder_of("GUNK") is None


def test_only_the_screwdriver_turns_the_switch() -> None:
    game = machine_game()
    give(game, "WRENC")
    assert game.execute("turn switch with wrench") == "It seems that a wrench won't do."


def test_the_lid_is_a_lid_only_in_the_machine_room() -> None:
    game = machine_game()
    assert game.execute("open machine") == "The lid opens."


def test_a_grue() -> None:
    game = at("WHOUS")
    game.insert("GRUE", "R:WHOUS")
    assert game.execute("examine grue") == string(game, "GRUE-DESC1")
    assert game.execute("find grue") == string(game, "GRUE-DESC2")


# ---- the gnome ------------------------------------------------------------------------------


def gnome_game() -> Game:
    game = at("LEDG2")
    game.insert("GNOME", "R:LEDG2")
    return game


def test_a_treasure_opens_the_gnomes_door() -> None:
    game = gnome_game()
    give(game, "EMERA")
    out = game.execute("give emerald to gnome")
    assert out.startswith("Thank you very much for the large emerald.  I don't believe \n")
    assert out.endswith("and he disappears from sight.")
    assert game.flag("GNOME-DOOR") and game.holder_of("GNOME") is None
    assert game.holder_of("EMERA") is None


def test_something_worthless_is_crunched() -> None:
    game = gnome_game()
    give(game, "LAMP")
    assert game.execute("give lamp to gnome") == (
        "'That wasn't quite what I had in mind', he says, crunching the\n"
        "lamp in his rock-hard hands."
    )
    assert game.holder_of("LAMP") is None and game.holder_of("GNOME") == "R:LEDG2"


def test_the_bomb_sends_him_away() -> None:
    game = gnome_game()
    give(game, "BRICK")
    game.remove("FUSE")
    game.insert("FUSE", "O:BRICK")
    game.state.clocks["FUSIN"].tick = 2
    assert game.execute("give brick to gnome") == (
        "'That certainly wasn't what I had in mind', he says, and disappears."
    )
    assert game.holder_of("BRICK") == "R:LEDG2" and not game.state.clocks["GNOIN"].enabled


def test_the_gnome_grows_nervous_and_leaves() -> None:
    game = gnome_game()
    assert game.execute("examine gnome") == "The gnome appears increasingly nervous."
    assert game.state.clocks["GNOIN"].tick == 4
    game.state.clocks["GNOIN"].tick = 1
    out = game.execute("wait")
    assert out.endswith(
        "The gnome glances at his watch.  'Oops.  I'm late for an\n"
        "appointment!' He disappears, leaving you alone on the ledge."
    )
    assert game.holder_of("GNOME") is None


# ---- the Tomb of the Unknown Implementer ----------------------------------------------------


def test_the_coke_bottles() -> None:
    game = at("WHOUS")
    give(game, "COKES", "LAMP")
    out = game.execute("throw lamp at bottles")
    assert out == (
        "Congratulations!  You've managed to break all those bottles.\n"
        "Fortunately for your feet, they were made of magic glass and disappear\n"
        "immediately.\n"
        "Somehow, the lamp managed to disappear as well."
    )
    assert game.holder_of("COKES") is None and game.holder_of("LAMP") is None


def test_the_heads_take_your_valuables_and_your_life() -> None:
    game = at("TOMB")
    give(game, "EMERA", "KNIFE")
    game.insert("COIN", "R:TOMB")
    assert game.holder_of("HEADS") == "R:TOMB"
    out = game.execute("take heads")
    assert out.startswith(string(game, "HEADSTR1"))
    assert string(game, "HEADSTR") in out
    assert game.contents_of("O:LCASE") == ["COIN", "EMERA"]
    assert game.holder_of("LCASE") == "R:LROOM"


def test_the_implementers_do_not_answer() -> None:
    game = at("TOMB")
    assert (
        game.execute("hello heads") == "The implementers are dead; therefore they do not respond."
    )


# ---- the flask, the stove and the well ------------------------------------------------------


def test_opening_the_flask_is_fatal() -> None:
    game = at("WHOUS")
    give(game, "FLASK")
    out = game.execute("open flask")
    assert out.startswith(string(game, "VAPORS"))
    assert game.state.deaths == 1
    assert game.state.room_desc["WHOUS"] == "Noxious vapors prevent your entry."


def test_breaking_the_flask_is_fatal() -> None:
    game = at("WHOUS")
    give(game, "FLASK")
    out = game.execute("throw flask at house")
    assert out.startswith("The flask breaks into pieces.\n" + string(game, "VAPORS"))
    assert not game.bit("FLASK", "OVISON")


def test_the_stove_is_too_hot() -> None:
    game = at("WHOUS")
    game.insert("STOVE", "R:WHOUS")
    assert game.execute("take stove") == "The intense heat of the stove keeps you away."
    # FEEL is a synonym of RUB, so the source's FEEL test never matches.
    assert game.execute("feel stove").startswith("Fiddling with")


def test_things_thrown_down_the_well_stay_there() -> None:
    game = at("TWELL")
    give(game, "LAMP")
    assert game.execute("throw lamp into well") == (
        "The lamp is now sitting at the bottom of the well."
    )
    assert game.holder_of("LAMP") == "R:BWELL"


# ---- the slide ------------------------------------------------------------------------------


def test_the_slide_takes_you_and_your_things_down() -> None:
    game = at("SLIDE")
    out = game.execute("enter chute")
    assert out.startswith("You tumble down the slide....\n")
    assert game.state.location == "CELLA"
    game = at("SLIDE")
    give(game, "LAMP")
    assert game.execute("put lamp in chute") == "The lamp falls through the slide and is gone."
    assert game.holder_of("LAMP") == "R:CELLA"


# ---- the brochure ---------------------------------------------------------------------------


def test_the_brochure_is_sent_for_and_arrives() -> None:
    game = at("KITCH")
    game.rng = FixedRandom(0)
    assert game.execute("send for brochure") == "Ok, but you know the postal service..."
    assert game.execute("send for brochure") == "It's probably on the way."
    assert game.execute("find brochure") == "It's probably on the way."
    game.apply_room_action("KITCH", "GO-IN")
    assert game.state.clocks["BROIN"].tick == 3
    game.state.clocks["BROIN"].tick = 1
    out = game.execute("wait")
    assert "There is a knocking sound from the front of the house." in out
    assert game.holder_of("BROCH") == "O:MAILB" and game.flag("BRFLAG2")
    assert game.execute("send for brochure") == "Why? Do you need another one?"


def test_reading_the_brochure() -> None:
    game = at("WHOUS")
    game.user = "R. HACKER"
    give(game, "BROCH")
    out = game.execute("read brochure")
    assert out.startswith(string(game, "BRO1") + "R. HACKER" + string(game, "BRO2"))
    assert "Affixed loosely to the brochure is a small stamp." in out
    out = game.execute("read brochure")
    assert out.endswith("Affixed loosely to the brochure is a small stamp.")
    assert game.execute("take stamp") == "Taken."
    assert not game.bit("BROCH", "CONTBIT")


def test_no_brochure_here() -> None:
    game = at("WHOUS")
    assert game.execute("take free brochure") == "I don't see any brochure here."


# ---- the cretin -----------------------------------------------------------------------------


def test_the_player_as_an_object() -> None:
    game = at("WHOUS")
    assert game.execute("take me") == "How romantic!"
    give(game, "KNIFE", "LAMP")
    assert game.execute("give knife to me") == "Done."
    assert game.contents_of(PLAYER)[0] == "KNIFE"
