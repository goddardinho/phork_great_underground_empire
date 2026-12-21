"""The palantir rooms and the crystal spheres (act3.mud, "PALANTIRS, ETC."): the oak door with
its keyhole and lid, the barred window, the rusty key, the welcome mat under the door and the
spheres that show a distant room. Importing this module registers them.
"""

from __future__ import annotations

from phork.actions.caves import go_and_look
from phork.actions.house import open_close
from phork.engine.describe import room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action
from phork.model import object_holder, room_holder

# PALOBJS: what fits in the keyholes; SMALL-PAPERS: what goes under the door
PALOBJS = ("SCREW", "KEYS", "STICK", "PKEY")
SMALL_PAPERS = ("BLABE", "LABEL", "CARD", "WARNI", "PAPER", "GUIDE")


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def _in_keyhole(game: Game, keyhole: str) -> list[str]:
    return game.contents_of(object_holder(keyhole))


def _plid(game: Game, first: str = "PLID1", second: str = "PLID2") -> str:
    """PLID: the lid (or whatever is given instead) of the side of the door you are on."""
    return first if game.holder_of(first) == room_holder(game.state.location) else second


def _pkh(keyhole: str, this: bool = False) -> str:
    """PKH: the keyhole on the other side of the door, or this very one."""
    return "PKH2" if (keyhole == "PKH1") != this else "PKH1"


def _pdoor(game: Game, side: str, lid: str, keyhole: str) -> bool:
    """PDOOR: the lines about the door, its lock and the mat, which looking through the window
    leaves out."""
    if game.flag("PLOOK"):
        game.set_flag("PLOOK", False)
        return False
    game.tell(f"On the {side}{_string(game, 'PAL-DOOR')}")
    if not game.bit(lid, "OPENBIT"):
        game.tell("covered by a thin metal lid ", end="")
    game.tell("lies within the lock.")
    if inside := _in_keyhole(game, keyhole):
        game.tell(f"A {game.name(inside[0])} is in place within the keyhole.")
    if game.flag("MUD"):
        game.tell("The edge of a welcome mat is visible under the door.")
        if (lying := game.state.matobj) is not None:
            game.tell(f"Lying on the mat is a {game.name(lying)}.")
        return True
    return False


def _pcheck(game: Game, verb: str) -> None:
    """PCHECK: after every command in the two rooms: the lid falls if you take a second thing
    through the keyhole, what is in a keyhole is not described, and the mat is where the door is."""
    cmd = game.cmd
    if cmd is None or cmd.prso is None:
        return
    game.set_flag("PLOOK", False)
    lid = _plid(game)
    if verb == "TAKE" and cmd.prso in PALOBJS and game.bit(lid, "OPENBIT"):
        if game.flag("PTOUCH"):
            game.tell("The lid falls to cover the keyhole.")
            game.clear_bit(lid, "OPENBIT")
        else:
            game.set_flag("PTOUCH", True)
    for thing in PALOBJS:
        if thing in _in_keyhole(game, "PKH1") or thing in _in_keyhole(game, "PKH2"):
            game.set_bit(thing, "NDESCBIT")
        else:
            game.clear_bit(thing, "NDESCBIT")
    holder = game.holder_of("MAT")
    if holder is None or not holder.startswith("R:"):
        game.set_flag("MUD", False)
    if game.flag("MUD"):
        game.remove("MAT")
        game.insert("MAT", room_holder(game.state.location))
        game.set_bit("MAT", "NDESCBIT")
    else:
        game.clear_bit("MAT", "NDESCBIT")


@room_action("PRM-ROOM")
def prm_room(game: Game, verb: str) -> bool:
    result = False
    if verb == "LOOK":
        game.tell("This is a tiny room, which has an exit to the east.")
        result = _pdoor(game, "north", "PLID1", "PKH1")
    _pcheck(game, verb)
    return result


@room_action("PALANTIR-ROOM")
def palantir_room(game: Game, verb: str) -> bool:
    result = False
    if verb == "LOOK":
        game.tell(_string(game, "PAL-ROOM"))
        result = _pdoor(game, "south", "PLID2", "PKH2")
    elif verb == "GO-IN":
        game.set_flag("PALAN-SOLVE", True)
        result = True
    _pcheck(game, verb)
    return result


@object_action("PKH-FUNCTION")
def pkh_function(game: Game, cmd: Command) -> bool:
    """PKH-FUNCTION: the keyholes. Pushing something into one pushes out what is in the other,
    which falls under the door (onto the mat, if it is there)."""
    here = game.state.location
    if cmd.verb == "LKIN":
        other = "PRM" if here == "PALAN" else "PALAN"
        if (
            game.bit("PLID1", "OPENBIT")
            and game.bit("PLID2", "OPENBIT")
            and not _in_keyhole(game, "PKH1")
            and not _in_keyhole(game, "PKH2")
            and game.lit(other)
        ):
            game.tell("You can barely make out a lighted room at the other end.")
        else:
            game.tell("No light can be seen through the keyhole.")
        return True
    if cmd.verb == "PUT":
        assert cmd.prso is not None and cmd.prsi is not None
        if not game.bit(_plid(game), "OPENBIT"):
            game.tell("The lid is in the way.")
        elif _in_keyhole(game, _pkh(cmd.prsi, True)):
            game.tell("The keyhole is blocked.")
        elif cmd.prso not in PALOBJS:
            game.tell(f"The {game.name(cmd.prso)} doesn't fit.")
        else:
            if pushed := list(_in_keyhole(game, _pkh(cmd.prsi))):
                game.tell(
                    "There is a faint noise from behind the door and a small cloud of\n"
                    "dust rises from beneath it."
                )
                game.remove(pushed[0])
                if game.flag("MUD"):
                    game.state.matobj = pushed[0]
            return False  # the ordinary PUT goes on and puts it in the keyhole
        return True
    return False


@object_action("PLID-FUNCTION")
def plid_function(game: Game, cmd: Command) -> bool:
    if cmd.verb in ("OPEN", "RAISE"):
        assert cmd.prso is not None
        game.tell("The lid is open.")
        game.set_bit(cmd.prso, "OPENBIT")
        return True
    if cmd.verb in ("CLOSE", "LOWER"):
        assert cmd.prso is not None
        if _in_keyhole(game, "PKH2" if game.state.location == "PALAN" else "PKH1"):
            game.tell("The keyhole is occupied.")
        else:
            game.tell("The lid covers the keyhole.")
            game.clear_bit(cmd.prso, "OPENBIT")
        return True
    return False


def _look_at(game: Game, room: str) -> None:
    """PLOOKAT: describe a room, as if you were in it, and come back."""
    here = game.state.location
    try:
        go_and_look(game, room)
    finally:
        game.goto(here)


@object_action("PWIND-FUNCTION")
def pwind_function(game: Game, cmd: Command) -> bool:
    if cmd.verb == "LKIN":
        game.set_flag("PLOOK", True)
        if game.bit("PDOOR", "OPENBIT"):
            game.tell("The door is open, dummy.")
        else:
            _look_at(game, "PRM" if game.state.location == "PALAN" else "PALAN")
        return True
    if cmd.verb == "GTHRO":
        game.tell("Perhaps if you were diced....")
        return True
    return False


@object_action("PDOOR-FUNCTION")
def pdoor_function(game: Game, cmd: Command) -> bool:
    """PDOOR-FUNCTION: the oak door, which only the rusty key unlocks."""
    here = game.state.location
    if cmd.verb == "LKUND" and game.flag("MUD"):
        game.tell("The welcome mat is under the door.")
        return True
    if cmd.verb == "UNLOC":
        if cmd.prsi == "PKEY":
            if _in_keyhole(game, _plid(game, "PKH1", "PKH2")):
                game.tell("The keyhole is blocked.")
            else:
                game.tell("The door is now unlocked.")
                game.set_flag("PUNLOCK", True)
        elif cmd.prsi == "KEYS":
            game.tell("These are apparently the wrong keys.")
        else:
            game.tell("It can't be unlocked with that.")
        return True
    if cmd.verb == "LOCK":
        if cmd.prsi == "PKEY":
            game.tell("The door is locked.")
            game.set_flag("PUNLOCK", False)
        else:
            game.tell("It can't be locked with that.")
        return True
    if cmd.verb == "PTUND" and cmd.prso in SMALL_PAPERS:
        game.tell("The paper is very small and vanishes under the door.")
        game.remove(cmd.prso)
        game.insert(cmd.prso, room_holder("PALAN" if here == "PRM" else "PRM"))
        return True
    if cmd.verb in ("OPEN", "CLOSE"):
        if game.flag("PUNLOCK"):
            assert cmd.prso is not None
            open_close(game, cmd.prso, cmd, "The door is now open.", "The door is now closed.")
        else:
            game.tell("The door is locked.")
        return True
    return False


@object_action("PKEY-FUNCTION")
def pkey_function(game: Game, cmd: Command) -> bool:
    """PKEY-FUNCTION: turning the key locks or unlocks the door."""
    if cmd.verb == "TURN":
        verb = "LOCK" if game.flag("PUNLOCK") else "UNLOC"
        return game.perform_verb(verb, "PDOOR", cmd.prso)
    return False


@object_action("PALANTIR")
def palantir(game: Game, cmd: Command) -> bool:
    """PALANTIR: peering into a crystal sphere shows the room that the next one lies in (the
    blue one the red one, the red one the one in the cage, and that one the blue one)."""
    if cmd.verb != "LKIN":
        return False
    here = game.state.location
    sees = {"PALAN": "PAL3", "PAL3": "SPHER"}.get(cmd.prso or "", "PALAN")
    holder = game.holder_of(sees)
    room: str | None
    if holder is not None and holder.startswith("O:"):
        room = game.room_of(sees)
    elif holder is not None and holder.startswith("R:"):
        room = holder[2:]
    else:
        room = here
    container = holder[2:] if holder is not None and holder.startswith("O:") else None
    if (
        room is None
        or not game.lit(room)
        or sees in game.state.thief_bag
        or (container is not None and not game.see_inside(container))
    ):
        game.tell("You see only darkness.")
        return True
    game.tell(
        "As you peer into the sphere, a strange vision takes shape of\n"
        "a distant room, which can be described clearly...."
    )
    typed = (cmd.verb, cmd.prso, cmd.prsi)
    try:
        game.clear_bit(sees, "OVISON")
        game.state.location = room
        room_info(game, 3)
        if here == room:
            game.tell("An astonished adventurer is staring into a crystal sphere.")
    finally:
        game.set_bit(sees, "OVISON")
        game.goto(here)
        cmd.verb, cmd.prso, cmd.prsi = typed
    game.tell("The vision fades, revealing only an ordinary crystal sphere.")
    return True
