"""The dumbwaiter, the machine and the grue (act2.mud).

The machine turns coal into a diamond and anything else into a piece of vitreous slag. The
slag's routine, which reacts to any verb, is what crumbles it: the source gives the slag no
container, so here the machine simply holds it.
"""

from __future__ import annotations

from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action
from phork.model import object_holder, room_holder

TOP_SHAFT = "TSHAF"
BOTTOM_SHAFT = "BSHAF"


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def cage_top(game: Game) -> bool:
    """CAGE-TOP!-FLAG: the basket starts at the top of the shaft."""
    return game.state.globals.get("CAGE-TOP", True)


@object_action("DUMBWAITER")
def dumbwaiter(game: Game, cmd: Command) -> bool:
    """DUMBWAITER: the two baskets of the shaft; one is up when the other is down."""
    top = cage_top(game)
    lit = game.lit()
    if cmd.verb == "RAISE":
        if top:
            game.tell(game.pick_one("DUMMY"))
            return True
        game.remove("TBASK")
        game.remove("FBASK")
        game.insert("TBASK", room_holder(TOP_SHAFT))
        game.insert("FBASK", room_holder(BOTTOM_SHAFT))
        game.tell("The basket is raised to the top of the shaft.")
        game.set_flag("CAGE-TOP", True)
        return True
    if cmd.verb == "LOWER":
        if not top:
            game.tell(game.pick_one("DUMMY"))
            return True
        game.remove("TBASK")
        game.remove("FBASK")
        game.insert("TBASK", room_holder(BOTTOM_SHAFT))
        game.insert("FBASK", room_holder(TOP_SHAFT))
        game.tell("The basket is lowered to the bottom of the shaft.")
        game.set_flag("CAGE-TOP", False)
        if lit and not game.lit():
            game.tell("It is now pitch black.")
        return True
    if "FBASK" in (cmd.prso, cmd.prsi):
        game.tell("The basket is at the other end of the chain.")
        return True
    if cmd.verb == "TAKE":
        game.tell("The cage is securely fastened to the iron chain.")
        return True
    return False


@room_action("MACHINE-ROOM")
def machine_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        state = "open." if game.bit("MACHI", "OPENBIT") else "closed."
        game.tell(_string(game, "MACHINE-DESC") + state)
        return True
    return False


@object_action("MACHINE-FUNCTION")
def machine_function(game: Game, cmd: Command) -> bool:
    """MACHINE-FUNCTION: the machine's lid, which only works in the machine room."""
    if game.state.location != "MACHI":
        return False
    if cmd.verb == "OPEN":
        if game.bit("MACHI", "OPENBIT"):
            game.tell(game.pick_one("DUMMY"))
        else:
            game.tell("The lid opens.")
            game.set_bit("MACHI", "OPENBIT")
        return True
    if cmd.verb == "CLOSE":
        if game.bit("MACHI", "OPENBIT"):
            game.tell("The lid closes.")
            game.clear_bit("MACHI", "OPENBIT")
        else:
            game.tell(game.pick_one("DUMMY"))
        return True
    return False


@object_action("MSWITCH-FUNCTION")
def mswitch_function(game: Game, cmd: Command) -> bool:
    """MSWITCH-FUNCTION: turning the switch with the screwdriver runs the machine."""
    if cmd.verb != "TURN":
        return False
    machine = object_holder("MACHI")
    if cmd.prsi != "SCREW":
        assert cmd.prsi is not None
        game.tell(f"It seems that a {game.name(cmd.prsi)} won't do.")
    elif game.bit("MACHI", "OPENBIT"):
        game.tell("The machine doesn't seem to want to do anything.")
    else:
        game.tell(
            "The machine comes to life (figuratively) with a dazzling display of\n"
            "colored lights and bizarre noises.  After a few moments, the\n"
            "excitement abates."
        )
        if game.holder_of("COAL") == machine:
            game.remove("COAL")
            game.insert("DIAMO", machine)
        elif game.contents_of(machine):
            game.state.contents[machine] = []
            game.insert("GUNK", machine)
    return True


@object_action("GUNK-FUNCTION")
def gunk_function(game: Game, cmd: Command) -> bool:
    """GUNK-FUNCTION: the slag crumbles at the first touch, whatever the verb."""
    container = game.holder_of("GUNK")
    if container is None or not container.startswith("O:"):
        return False
    game.remove("GUNK")
    game.tell(
        "The slag turns out to be rather insubstantial, and crumbles into dust\n"
        "at your touch.  It must not have been very valuable."
    )
    return True


@object_action("GRUE-FUNCTION")
def grue_function(game: Game, cmd: Command) -> bool:
    if cmd.verb == "EXAMI":
        game.tell(_string(game, "GRUE-DESC1"))
        return True
    if cmd.verb == "FIND":
        game.tell(_string(game, "GRUE-DESC2"))
        return True
    return False
