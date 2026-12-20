"""The Bank of Zork (act3.mud): the safety depository, the curtain of light, the viewing rooms,
the vault and the Gnome of Zurich. Importing this module registers them.

The curtain (`SCOL`) lets you through the walls of the depository into one viewing room, the
small room or the vault; `State.scol_room` is where it leads and `State.scol_active` the room
whose walls can be passed through. Whatever you take through is lost unless you hurry: the
clock SCLIN kills you in the vault and brings the gnome to the small room.
"""

from __future__ import annotations

from phork.actions.thief import bomb
from phork.engine.death import jigs_up
from phork.engine.describe import room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import exit_action, object_action, room_action, verb
from phork.model import PLAYER, room_holder

BOX = "BKBOX"
CURTAIN = "SCOL"
# SCOL-ROOMS: the viewing room each way out of the depository leads to
SCOL_ROOMS = {"EAST": "BKVE", "WEST": "BKVW", "NORTH": "BKTWI", "SOUTH": "BKVAU"}
# SCOL-WALLS: in each of those rooms, the wall to go through and where it leads
# (the wall's object, where it leads, and its first adjective, a direction)
SCOL_WALLS = {
    "BKVW": ("WEAST", "BKVE", "EAST"),
    "BKVE": ("WWEST", "BKVW", "WEST"),
    "BKTWI": ("WSOUT", "BKVAU", "SOUTH"),
    "BKVAU": ("WNORT", "BKTWI", "NORTH"),
}
GRAVE = "FCHMP"


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def held(game: Game, object_id: str) -> bool:
    """HELD?: carried, or inside something that is."""
    holder = game.holder_of(object_id)
    if holder == PLAYER:
        return True
    return holder is not None and holder.startswith("O:") and held(game, holder[2:])


@object_action("BILLS-OBJECT")
def bills_object(game: Game, cmd: Command) -> bool:
    """BILLS-OBJECT: any dealings with the bills count as solving the bank."""
    game.set_flag("BANK-SOLVE", True)
    if cmd.verb == "BURN":
        game.tell("Nothing like having money to burn!")
    elif cmd.verb == "EAT":
        game.tell("Talk about eating rich foods!")
        return True
    return False


def _leave(game: Game, room: str) -> str | bool:
    return False if held(game, "BILLS") or held(game, "PORTR") else room


@exit_action("BKLEAVEE")
def bk_leave_east(game: Game) -> str | bool:
    """BKLEAVEE: the alarm keeps the bills and the portrait in."""
    return _leave(game, "BKTE")


@exit_action("BKLEAVEW")
def bk_leave_west(game: Game) -> str | bool:
    return _leave(game, "BKTW")


@room_action("BKBOX-ROOM")
def bkbox_room(game: Game, verb: str) -> bool:
    """BKBOX-ROOM: the curtain leads back to the viewing room on the side you came in by."""
    if verb == "GO-IN":
        if game.fromdir in SCOL_ROOMS:
            game.state.scol_room = SCOL_ROOMS[game.fromdir]
        return True
    return False


@room_action("TELLER-ROOM")
def teller_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        side = "west" if game.state.location == "BKTW" else "east"
        game.tell(
            _string(game, "TELLER-DESC")
            + side
            + " side of room, above an open door, is a sign reading \n\n"
            "\t\tBANK PERSONNEL ONLY\n"
        )
        return True
    return False


@object_action("SCOL-OBJECT")
def scol_object_action(game: Game, cmd: Command) -> bool:
    return scol_object(game, cmd, None)


def scol_object(game: Game, cmd: Command, obj: str | None) -> bool:
    """SCOL-OBJECT: the curtain of light (and the walls, once it is active) lets things pass."""
    if cmd.verb in ("PUSH", "MOVE", "TAKE", "RUB"):
        game.tell("As you try, your hand seems to go through it.")
        return True
    if cmd.verb in ("POKE", "ATTAC", "KILL"):
        assert cmd.prsi is not None
        game.tell(f"The {game.name(cmd.prsi)} goes through it.")
        return True
    if cmd.verb == "THROW" and cmd.prsi is not None and cmd.prsi in (CURTAIN, obj):
        return through_object(game, cmd, cmd.prso)
    return False


@object_action("SCOLWALL")
def scolwall(game: Game, cmd: Command) -> bool:
    here = game.state.location
    wall = SCOL_WALLS.get(here)
    if here == game.state.scol_active and wall is not None and cmd.prso == wall[0]:
        return scol_object(game, cmd, cmd.prso)
    return False


def scol_obj(game: Game, obj: str, ticks: int, room: str) -> bool:
    """SCOL-OBJ: something thrown through the curtain or a wall."""
    game.clock_int("SCLIN", ticks)
    game.remove(obj)
    game.insert(obj, room_holder(room))
    if room == BOX:
        game.tell(f"The {game.name(obj)} passes through the wall and vanishes.")
        return True
    game.tell(f"The curtain dims slightly as the {game.name(obj)} passes through.")
    game.state.scol_room = None
    return True


def scol_through(game: Game, ticks: int, room: str) -> bool:
    """SCOL-THROUGH: you pass through, and the clock starts."""
    game.clock_int("SCLIN", ticks)
    game.goto(room)
    game.tell("You feel somewhat disoriented as you pass through...")
    return room_info(game)


@verb("GTHRO")
def through(game: Game, cmd: Command) -> bool:
    return through_object(game, cmd, None)


def through_object(game: Game, cmd: Command, obj: str | None) -> bool:
    """THROUGH: going through or into an object, which at the bank means the curtain and its
    walls. `obj` is something being thrown through them."""
    state, here, prso = game.state, game.state.location, cmd.prso
    curtain_room = state.scol_room
    if obj is None:
        if prso is None:
            return False
        if game.object_action(cmd):
            return True
        if game.bit(prso, "VEHBIT"):
            return game.perform_verb("BOARD", prso)
    if curtain_room is not None and (
        (obj is not None or prso == CURTAIN) or (here == BOX and prso == "WNORT")
    ):
        state.scol_active = curtain_room
        cmd.prso = None
        if obj is not None:
            return scol_obj(game, obj, 0, curtain_room)
        return scol_through(game, 6, curtain_room)
    wall = SCOL_WALLS.get(here)
    if here == state.scol_active and prso is not None and wall is not None and prso == wall[0]:
        state.scol_room = wall[1]
        cmd.prso, cmd.direction = None, wall[2]
        if obj is not None:
            return scol_obj(game, obj, 0, BOX)
        return scol_through(game, 0, BOX)
    assert prso is not None or obj is not None
    if obj is None and prso is not None and not game.bit(prso, "TAKEBIT"):
        if prso == CURTAIN:
            game.tell("You can't go more than part way through the curtain.")
        elif not game.object_action(cmd):
            game.tell(f"You hit your head against the {game.name(prso)} as you attempt this feat.")
        return True
    if obj is not None:
        game.tell("You can't do that!")
    elif prso is not None and not (game.holder_of(prso) or "").startswith("R:"):
        game.tell("That would involve quite a contortion!")
    else:
        game.tell(game.pick_one("YUKS"))
    return True


@object_action("SCOL-CLOCK")
def scol_clock(game: Game, cmd: Command) -> bool:
    """SCOL-CLOCK: the curtain fades. In the vault the alarm kills you; in the small room the
    Gnome of Zurich is sent for."""
    here = game.state.location
    game.state.scol_active = GRAVE
    if here == "BKVAU":
        return jigs_up(game, _string(game, "ALARM-VOICE"))
    if here == "BKTWI" and not game.flag("ZGNOME-FLAG"):
        game.clock_int("ZGNIN", 5)
        game.set_flag("ZGNOME-FLAG", True)
    return True


@object_action("ZGNOME-INIT")
def zgnome_init(game: Game, cmd: Command) -> bool:
    if cmd.verb == "C-INT" and game.state.location == "BKTWI":
        game.clock_int("ZGLIN", 12)
        game.tell(_string(game, "ZGNOME-DESC"))
        game.insert("ZGNOM", room_holder(game.state.location))
    return True


@object_action("ZGNOME-FUNCTION")
def zgnome_function(game: Game, cmd: Command) -> bool:
    """ZGNOME-FUNCTION: the Gnome of Zurich shows you out of the bank for a treasure. Also the
    clock ZGLIN."""
    here = game.state.location
    if cmd.verb in ("GIVE", "THROW"):
        prso = cmd.prso
        assert prso is not None
        if game.otval(prso) != 0:
            game.tell(
                f"The gnome carefully places the {game.name(prso)} in the\n"
                "deposit box.  'Let me show you the way out,' he says, making it clear\n"
                "he will be pleased to see the last of you.  Then, you are momentarily\n"
                "disoriented, and when you recover you are back at the Bank Entrance."
            )
            game.remove("ZGNOM")
            game.remove(prso)
            game.clock_disable("ZGLIN")
            game.goto("BKENT")
        elif bomb(game, prso):
            game.remove("ZGNOM")
            if game.holder_of("BRICK") != room_holder(here):
                game.remove("BRICK")
                game.insert("BRICK", room_holder(here))
            game.clock_disable("ZGLIN")
            game.clock_disable("ZGNIN")
            game.tell(_string(game, "ZGNOME-POP-1"))
        else:
            game.tell(_string(game, "ZGNOME-POP"))
            game.remove(prso)
        return True
    if cmd.verb == "C-INT":
        if here == "BKTWI":
            game.tell(_string(game, "ZGNOME-BYE"))
        game.remove("ZGNOM")
        return True
    if cmd.verb in ("KILL", "ATTAC", "POKE"):
        game.tell(
            "The gnome says 'Well, I never...' and disappears with a snap of his\n"
            "fingers, leaving you alone."
        )
        game.remove("ZGNOM")
        game.clock_disable("ZGLIN")
        return True
    game.tell("The gnome appears increasingly impatient.")
    return True
