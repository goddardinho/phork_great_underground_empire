"""The white house and living room (act1.mud, "THE WHITE HOUSE")."""

from __future__ import annotations

from phork.engine.death import score_bless
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import exit_action, object_action, room_action
from phork.model import PLAYER, object_holder


@object_action("DDOOR-FUNCTION")
def dungeon_door(game: Game, cmd: Command) -> bool:
    """DDOOR-FUNCTION: the doors that are only there to look at (the wooden door with the
    engravings, the stone door, the front door seen from inside)."""
    if cmd.verb == "OPEN":
        game.tell("The door cannot be opened.")
    elif cmd.verb == "BURN":
        game.tell("You cannot burn this door.")
    elif cmd.verb == "MUNG":
        game.tell(game.pick_one("DOORMUNGS"))
    else:
        return False
    return True


@room_action("TIME")
def strange_passage(game: Game, verb: str) -> bool:
    """TIME: the action the source gives the Strange Passage is the MDL function of that name,
    which tells the time and does nothing in the game."""
    return False


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def open_close(game: Game, object_id: str, cmd: Command, opened: str, closed: str) -> bool:
    """OPEN-CLOSE"""
    if cmd.verb == "OPEN":
        if game.bit(object_id, "OPENBIT"):
            game.tell(game.pick_one("DUMMY"))
        else:
            game.tell(opened)
            game.set_bit(object_id, "OPENBIT")
        return True
    if cmd.verb == "CLOSE":
        if game.bit(object_id, "OPENBIT"):
            game.tell(closed)
            game.clear_bit(object_id, "OPENBIT")
        else:
            game.tell(game.pick_one("DUMMY"))
        return True
    return False


@object_action("WINDOW-FUNCTION")
def window_function(game: Game, cmd: Command) -> bool:
    return open_close(
        game,
        "WINDO",
        cmd,
        "With great effort, you open the window far enough to allow entry.",
        "The window closes (more easily than it opened).",
    )


@room_action("EAST-HOUSE")
def east_house(game: Game, verb: str) -> bool:
    if verb != "LOOK":
        return False
    state = "open." if game.bit("WINDO", "OPENBIT") else "slightly ajar."
    game.tell(
        "You are behind the white house.  In one corner of the house there\n"
        "is a small window which is " + state
    )
    return True


@room_action("CELLAR")
def cellar(game: Game, verb: str) -> bool:
    """CELLAR: the trap door crashes shut behind the first visitor who left it open."""
    if verb == "LOOK":
        game.tell(_string(game, "CELLA-DESC"))
        return True
    if verb == "GO-IN" and game.bit("DOOR", "OPENBIT") and not game.bit("DOOR", "TOUCHBIT"):
        game.clear_bit("DOOR", "OPENBIT")
        game.set_bit("DOOR", "TOUCHBIT")
        game.tell("The trap door crashes shut, and you hear someone barring it.")
        return True
    return False


@room_action("KITCHEN")
def kitchen(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "KITCH-DESC"), end="")
        game.tell("open." if game.bit("WINDO", "OPENBIT") else "slightly ajar.")
        return True
    if verb == "GO-IN" and game.flag("BRFLAG1") and not game.flag("BRFLAG2"):
        game.clock_int("BROIN", 3)
        return True
    return False


def otval_frob(game: Game, object_ids: list[str]) -> int:
    """OTVAL-FROB: treasure value of a list of objects and everything inside them."""
    return sum(
        game.otval(i) + otval_frob(game, game.contents_of(object_holder(i))) for i in object_ids
    )


@room_action("LIVING-ROOM")
def living_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(
            _string(game, "LROOM-DESC1" if game.flag("MAGIC-FLAG") else "LROOM-DESC2"), end=""
        )
        door_open = game.bit("DOOR", "OPENBIT")
        if game.flag("RUG-MOVED") and door_open:
            game.tell("and a rug lying beside an open trap-door.")
        elif game.flag("RUG-MOVED"):
            game.tell("and a closed trap-door at your feet.")
        elif door_open:
            game.tell("and an open trap-door at your feet.")
        else:
            game.tell("and a large oriental rug in the center of the room.")
        return True
    cmd = game.cmd
    if verb == "TAKE" or (verb == "PUT" and cmd is not None and cmd.prsi == "TCASE"):
        trophies = otval_frob(game, game.contents_of(object_holder("TCASE")))
        game.state.score = game.state.raw_score + trophies
        score_bless(game)
        return True
    return False


@object_action("TROPHY-CASE")
def trophy_case(game: Game, cmd: Command) -> bool:
    if cmd.verb != "TAKE":
        return False
    game.tell(
        "The trophy case is securely fastened to the wall (perhaps to foil any\n"
        "attempt by robbers to remove it)."
    )
    return True


@object_action("TRAP-DOOR")
def trap_door(game: Game, cmd: Command) -> bool:
    here = game.state.location
    if cmd.verb in ("OPEN", "CLOSE") and here == "LROOM":
        return open_close(
            game,
            "DOOR",
            cmd,
            "The door reluctantly opens to reveal a rickety staircase descending\ninto darkness.",
            "The door swings shut and closes.",
        )
    if here == "CELLA":
        if cmd.verb == "OPEN":
            game.tell("The door is locked from above.")
        else:
            game.tell(game.pick_one("DUMMY"))
        return True
    return False


@object_action("RUG")
def rug(game: Game, cmd: Command) -> bool:
    if cmd.verb == "LIFT":
        game.tell(
            "The rug is too heavy to lift, but in trying to take it you have \n"
            "noticed an irregularity beneath it."
        )
        return True
    if cmd.verb == "MOVE":
        if game.flag("RUG-MOVED"):
            game.tell(
                "Having moved the carpet previously, you find it impossible to move\nit again."
            )
        else:
            game.tell(
                "With a great effort, the rug is moved to one side of the room.\n"
                "With the rug moved, the dusty cover of a closed trap-door appears."
            )
            game.set_bit("DOOR", "OVISON")
            game.set_flag("RUG-MOVED", True)
        return True
    if cmd.verb == "TAKE":
        game.tell("The rug is extremely heavy and cannot be carried.")
        return True
    if cmd.verb == "LKUND" and not game.flag("RUG-MOVED") and not game.bit("DOOR", "OPENBIT"):
        game.tell("Underneath the rug is a closed trap door.")
        return True
    return False


@exit_action("CHIMNEY-FUNCTION")
def chimney_function(game: Game) -> str | bool:
    carried = game.contents_of(PLAYER)
    if len(carried) <= 2 and "LAMP" in carried:
        game.set_flag("LIGHT-LOAD", True)
        # the door will slam shut next time too, since this way up doesn't count
        if not game.bit("DOOR", "OPENBIT"):
            game.clear_bit("DOOR", "TOUCHBIT")
        return False
    if not carried:
        game.tell("Going up empty-handed is a bad idead.")
        return True
    game.set_flag("LIGHT-LOAD", False)
    return False


@exit_action("COFFIN-CURE")
def coffin_cure(game: Game) -> str | bool:
    game.set_flag("EGYPT-FLAG", "COFFI" not in game.contents_of(PLAYER))
    return False
