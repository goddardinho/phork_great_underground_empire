from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.engine.containers import digger, dput, eat
from phork.engine.describe import print_cont
from phork.engine.parser import Command
from phork.model import PLAYER
from tests.helpers import make_game


@pytest.fixture(autouse=True)
def plain_routines(monkeypatch: pytest.MonkeyPatch) -> None:
    """Routines that are not ported yet and are not what these tests are about."""
    for name in ("MAT-FUNCTION", "TROPHY-CASE", "DDOOR-FUNCTION", "TORCH-OBJECT"):
        monkeypatch.setitem(registry.OBJECT_ACTIONS, name, lambda game, cmd: False)
    for name in ("MAZE-11", "CLEARING"):
        monkeypatch.setitem(registry.ROOM_ACTIONS, name, lambda game, verb: False)


def give(game: Game, *object_ids: str) -> None:
    for object_id in object_ids:
        game.remove(object_id)
    game.state.contents[PLAYER] = [*game.state.contents.get(PLAYER, []), *object_ids]


def kitchen() -> Game:
    game = make_game()
    game.state.location = "KITCH"
    return game


def test_looking_inside() -> None:
    game = make_game()
    assert game.execute("look in mailbox") == "The mailbox is closed."
    game.execute("open mailbox")
    assert game.execute("look in mailbox") == "The mailbox contains:\n A leaflet"
    game.execute("take leaflet")
    assert game.execute("look in mailbox") == "The mailbox is empty."
    assert game.execute("look inside mat") == "I don't know how to look inside a welcome mat."
    assert game.execute("look in door") == "The door is closed."
    game.state.location = "KITCH"
    assert game.execute("look in bottle") == "The glass bottle contains:\n A quantity of water"


def test_a_door_that_is_open() -> None:
    game = make_game()
    game.state.location = "LROOM"
    game.execute("move rug")
    game.execute("open trap door")
    assert game.execute("look in trap door") == (
        "The trap door is open, but I can't tell what's beyond it."
    )


def test_looking_under() -> None:
    game = make_game()
    game.state.location = "LROOM"
    assert game.execute("look under rug") == "Underneath the rug is a closed trap door."
    assert game.execute("look under case") == "There is nothing interesting there."


def test_finding() -> None:
    game = make_game()
    game.execute("open mailbox")
    assert game.execute("find mailbox") == "There is a mailbox here."
    assert game.execute("find leaflet") == (
        "There is a leaflet here.\nIt is in the mailbox, which is in the room."
    )
    game.execute("take leaflet")
    assert game.execute("find leaflet") == "You are carrying a leaflet."
    game.state.location = "LROOM"
    assert game.execute("find leaflet") == "You are carrying a leaflet."


def test_filling_with_something_that_is_not_water() -> None:
    game = kitchen()
    give(game, "ADVER")
    game.set_bit("SBAG", "OPENBIT")
    assert game.execute("fill sack with leaflet") == "Done."
    assert game.holder_of("ADVER") == "O:SBAG"


def test_fill_asks_with_what_unless_there_is_water_here() -> None:
    game = kitchen()
    assert game.execute("fill sack") == "With what?"
    assert game.state.orphan.verb == "FILL" and game.state.orphan.slot1 == "SBAG"
    game.state.location = "STREA"
    game.set_flag("ALWAYS-LIT", True)
    give(game, "BOTTL")
    game.remove("WATER")
    game.set_bit("BOTTL", "OPENBIT")
    assert game.execute("fill bottle") == "The bottle is now full of water."
    assert game.holder_of("WATER") == "O:BOTTL"
    # the source takes the water out before putting it in, so a full bottle is "filled" again
    assert game.execute("fill bottle") == "The bottle is now full of water."


def test_a_closed_bottle_cannot_be_filled() -> None:
    game = kitchen()
    give(game, "BOTTL")
    game.remove("WATER")
    game.state.location = "STREA"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute("fill bottle with water") == "The bottle is closed."


def test_drinking_the_water() -> None:
    game = kitchen()
    give(game, "BOTTL")
    assert game.execute("drink water") == "I can't reach the quantity of water."  # bottle closed
    game.set_bit("BOTTL", "OPENBIT")
    assert game.execute("drink water") == (
        "Thank you very much.  I was rather thirsty (from all this talking,\nprobably)."
    )
    assert game.holder_of("WATER") is None
    game.state.location = "STREA"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute("drink water").startswith("Thank you very much.  I was rather thirsty")


def test_eating() -> None:
    game = kitchen()
    give(game, "FOOD")
    assert game.execute("eat food") == "Thank you very much.  It really hit the spot."
    assert game.holder_of("FOOD") is None
    game = kitchen()
    eat(game, Command("EAT", "MAT"))
    assert game.flush() == "I don't think that the welcome mat would agree with you.\n"
    eat(game, Command("EAT", "FOOD"))  # on the table, not held
    assert game.flush() == "I think you should get that first.\n"


def test_the_bottle_breaks() -> None:
    game = kitchen()
    give(game, "BOTTL")
    assert game.perform_verb("THROW", "BOTTL")
    assert game.flush() == "The bottle hits the far wall and shatters.\n"
    assert game.holder_of("BOTTL") is None


def test_the_bottle_spills_when_shaken_open() -> None:
    game = kitchen()
    give(game, "BOTTL")
    game.set_bit("BOTTL", "OPENBIT")
    assert game.execute("shake bottle") == "The water spills to the floor and evaporates."
    assert game.holder_of("WATER") is None


def test_pouring_the_water_out() -> None:
    game = kitchen()
    give(game, "BOTTL")
    game.set_bit("BOTTL", "OPENBIT")
    assert game.execute("pour water") == "The water spills to the floor and evaporates immediately."
    assert game.holder_of("WATER") is None


def test_pouring_water_on_things() -> None:
    game = kitchen()
    give(game, "BOTTL", "LAMP")
    game.set_bit("BOTTL", "OPENBIT")
    assert game.execute("pour water on mat") == "I can't see any mat here."
    game.state.location = "LROOM"
    game.insert("MAT", "R:LROOM")
    assert game.execute("pour water on mat") == (
        "The water spills over the welcome mat and to the floor where it evaporates."
    )
    game.insert("WATER", "O:BOTTL")
    assert game.execute("pour water on lamp") == (
        "The water spills over the lamp and to the floor where it evaporates."
    )  # (the lamp has no flame bit; only the torch and the candles are flaming)
    give(game, "TORCH")
    game.insert("WATER", "O:BOTTL")
    assert game.execute("pour water on torch") == "The water evaporates before it gets close."
    give(game, "CANDL")
    game.insert("WATER", "O:BOTTL")
    assert game.execute("pour water on candles") == "The pair of candles is extinguished."
    assert game.bit("CANDL", "ONBIT")  # the source only says so
    assert game.execute("pour mat on lamp") == "You can't pour that on anything."


def test_taking_water_from_the_bottle_takes_the_bottle() -> None:
    game = kitchen()
    game.set_bit("BOTTL", "OPENBIT")
    assert game.execute("take water") == "Taken."
    assert game.holder_of("BOTTL") == PLAYER


def test_water_in_a_held_bottle_is_already_yours_and_stream_water_slips_away() -> None:
    game = kitchen()
    give(game, "BOTTL")
    game.set_bit("BOTTL", "OPENBIT")
    assert game.execute("take water") == "Nothing happens."
    game.state.location = "STREA"
    game.set_flag("ALWAYS-LIT", True)
    game.remove("BOTTL")
    assert game.execute("take water") == "The water slips through your fingers."


def test_the_grating_and_its_lock() -> None:
    game = make_game()
    game.state.location = "MGRAT"
    game.set_flag("ALWAYS-LIT", True)
    give(game, "KEYS")
    assert game.execute("up") == "You can't go through the closed grating."
    assert game.execute("open grate") == "The grating is locked."
    assert game.execute("unlock grate with keys") == "The grate is unlocked."
    assert game.execute("up") == "The grate is closed."  # DPUT changed what the door says
    assert game.execute("open grate") == "The grating opens to reveal trees above you."
    assert game.room_bit("MGRAT", "RLIGHTBIT")
    assert game.execute("close grate") == "The grating is closed."
    assert not game.room_bit("MGRAT", "RLIGHTBIT")
    assert game.execute("lock grate with keys") == "The grate is locked."
    assert game.execute("up") == "The grate is locked."
    assert game.execute("open grate") == "The grating is locked."


def test_the_grating_seen_from_above() -> None:
    game = make_game()
    game.state.location = "CLEAR"
    game.set_flag("GRUNLOCK", True)
    assert game.execute("open grate") == "The grating opens."
    # both sides are one door: what is said on one side is said on the other
    dput(game, "GRATE", "Shut tight.")
    game.execute("close grate")
    assert game.execute("down") == "Shut tight."
    game.state.location = "MGRAT"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute("up") == "Shut tight."


def test_locking_and_unlocking_the_wrong_things() -> None:
    game = make_game()
    assert game.execute("lock mailbox with keys") == "I can't see any keys here."
    give(game, "KEYS")
    assert game.execute("lock mailbox with keys") == "It doesn't seem to work."
    assert game.execute("unlock mailbox with keys") == "It doesn't seem to work."
    game.state.location = "MGRAT"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute("unlock grate with lamp") == "I can't see any lamp here."
    give(game, "LAMP")
    assert game.execute("unlock grate with lamp") == "Can you unlock a grating with a lamp?"


def test_turning() -> None:
    game = make_game()
    give(game, "KEYS")
    game.set_bit("MAT", "TURNBIT")
    assert game.execute("turn mailbox with keys") == "You can't turn that!"
    assert game.execute("turn mat with keys") == "Nothing happens."


def test_turning_with_something_that_is_not_a_tool() -> None:
    game = make_game()
    give(game, "ADVER")
    game.set_bit("MAILB", "TURNBIT")
    assert game.execute("turn mailbox with leaflet") == (
        "You certainly can't turn it with a leaflet."
    )


def test_spinning_and_the_pump() -> None:
    game = make_game()
    assert game.execute("spin mat") == "That cannot be turned."
    give(game, "PUMP")
    assert game.execute("inflate mat with pump") == "How can you inflate that?"
    assert game.execute("deflate mat") == "Come on, now!"
    assert game.execute("pump up mat") == "How can you inflate that?"
    game.remove("PUMP")
    assert game.execute("pump up mat") == "I really don't see how."


def test_digging() -> None:
    game = make_game()
    give(game, "KEYS", "LAMP")
    digger(game, Command("DIG", "MAT", "KEYS"))
    digger(game, Command("DIG", "MAT", "LAMP"))
    assert game.flush() == (
        "Digging with the set of skeleton keys is slow and tedious.\n"
        "Digging with a lamp is silly.\n"
    )


def test_brushing_teeth() -> None:
    game = make_game()
    give(game, "LAMP")
    assert game.execute("brush mat") == "If you wish, but I can't understand why??"
    assert game.execute("brush teeth") == (
        "Dental hygiene is highly recommended, but I'm not sure what you want\nto brush them with."
    )
    assert game.execute("brush teeth with lamp") == "A nice idea, but with a lamp?"
    give(game, "PUTTY")
    out = game.execute("brush teeth with putty")
    assert "your mouth gets glued together (with your nose)" in out
    assert game.state.deaths == 1


def test_oiling() -> None:
    game = make_game()
    give(game, "PUTTY", "LAMP")
    assert game.execute("oil lamp with putty") == "That's not very useful."
    give(game, "ADVER")
    assert (
        game.execute("oil lamp with leaflet") == "You probably put spinach in your gas tank, too."
    )


def test_an_object_with_an_empty_first_description_is_listed_as_a_blank_line() -> None:
    """In MDL "" is a value, so PRINT-CONT prints the rusty key's empty ODESCO as a line of its
    own and does not list it again."""
    game = make_game()
    game.set_bit("MAILB", "OPENBIT")
    game.state.contents["O:MAILB"] = ["PKEY"]
    print_cont(game, "MAILB", "")
    assert game.flush() == "\n"
