"""The mirror box of the end game (act4.mud, "It's All Done with Mirrors"): a long hallway with
a stone channel in the floor and a wooden box that slides along it, turns on the compass rose
in the middle, and has mirrors and doors in its sides; the guardian statues that watch the
middle of the hall; and the red beam and button that open the box. Importing this module
registers them.

The box's state is `State.mdir` (which way it faces, in degrees, 0 being north), `State.mloc`
(the hallway it is over), `State.poleup`, `State.mr1` and `State.mr2` (its two mirrors are
whole), and the flags `MIRROR-OPEN`, `WOOD-OPEN` and `MRSWPUSH`.
"""

from __future__ import annotations

from phork.engine.death import jigs_up
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import exit_action, object_action, room_action
from phork.model import PLAYER, room_holder

NORTH_END = "MRD"  # NORTHEND
SOUTH_END = "MRA"  # SOUTHEND
START_ROOM = "MRB"  # STARTROOM
WOOD_CLOSES = "The pine wall closes quietly."
# DIRVEC: the compass directions and their angles; LONGDIRS: what the compass rose says
DIRVEC = {
    "NORTH": 0,
    "NE": 45,
    "EAST": 90,
    "SE": 135,
    "SOUTH": 180,
    "SW": 225,
    "WEST": 270,
    "NW": 315,
}
LONGDIRS = (
    "north",
    "northeast",
    "east",
    "southeast",
    "south",
    "southwest",
    "west",
    "northwest",
)


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def north_south(mdir: int) -> bool:
    """N-S: the box lies along the hall."""
    return mdir % 180 == 0


def _door(game: Game, door: str) -> str:
    return "open." if game.bit(door, "OPENBIT") else "closed."


def _exit_room(game: Game, room: str, direction: str) -> str | None:
    """The room a room's exit in that direction leads to, if it has one."""
    exit_ = game.world.rooms[room].exits.get(direction)
    if exit_ is None or exit_.kind not in ("room", "conditional"):
        return None
    return exit_.to


# ---- walking past and into the box ------------------------------------------------------


def mirror_block(game: Game, direction: str, mdir: int) -> None:
    """MIRBLOCK: it is a mirror (or what is left of one) that stands in the way."""
    if direction == "SOUTH":
        mdir = (mdir + 180) % 360
    state = game.state
    if (mdir == 270 and not state.mr1) or (mdir == 90 and not state.mr2):
        game.tell("There is a large broken mirror blocking your way.")
    else:
        game.tell("There is a large mirror blocking your way.")


@exit_action("MRGO")
def mirror_go(game: Game) -> str | bool:
    """MRGO: the exits of the hallways. You cannot walk through the box where it is: north and
    south are blocked by its walls, and the diagonals lead into the narrow rooms beside it when
    it lies along the hall."""
    assert game.cmd is not None
    direction = game.cmd.direction or ""
    target = _exit_room(game, game.state.location, direction)
    assert target is not None
    state = game.state
    if direction in ("NORTH", "SOUTH"):
        if state.mloc == target:
            if north_south(state.mdir):
                game.tell("There is a wooden wall blocking your way.")
            else:
                mirror_block(game, direction, state.mdir)
            return False
        return target
    if state.mloc == target:
        if north_south(state.mdir):
            side = "E" if direction in ("NE", "SE") else "W"
            return target + side
        mirror_block(game, direction, state.mdir)
        return False
    return target


def narrow_side(game: Game) -> str:
    """MIREW: the narrow room beside the box, on the side it faces."""
    return game.state.mloc + ("W" if game.state.mdir == 0 else "E")


def box_exit(game: Game, north: bool, leaving: bool = False) -> str | None:
    """MIRNS: the hallway north or south of the box, if there is one (at the ends of the hall
    you may only leave by it)."""
    state = game.state
    if not leaving and (
        (north and state.mloc == NORTH_END) or (not north and state.mloc == SOUTH_END)
    ):
        return None
    return _exit_room(game, state.mloc, "NORTH" if north else "SOUTH")


def mirror_here(game: Game, room: str) -> int | bool:
    """MIRROR-HERE?: 1 or 2 for the mirror (or panel) of the box that can be seen from here, or
    false."""
    state = game.state
    if len(room) == 4:
        return 1 if 180 == state.mdir + (0 if room[3] == "E" else 180) else 2
    if north_south(state.mdir):
        return False
    return mirror_direction(game, "NORTH", room) or mirror_direction(game, "SOUTH", room)


def mirror_direction(game: Game, direction: str, room: str) -> int | bool:
    """MIRROR-DIR?: with the box in the next room to the north, which of its mirrors faces
    this way (1) or the other (2)."""
    state = game.state
    if _exit_room(game, room, "NORTH") != state.mloc:
        return False
    if (direction == "NORTH" and 180 < state.mdir < 360) or (
        direction == "SOUTH" and 0 < state.mdir < 180
    ):
        return 1
    return 2


@exit_action("MIRIN")
def mirror_in(game: Game) -> str | bool:
    """MIRIN: into the box through its open mirror."""
    if mirror_here(game, game.state.location) == 1:
        if game.flag("MIRROR-OPEN"):
            return "INMIR"
        game.tell("The panel is closed.")
        return False
    game.tell("The structure blocks your way.")
    return True


@exit_action("MIROUT")
def mirror_out(game: Game) -> str | bool:
    """MIROUT: out of the box, through the open mirror or the open pine door."""
    assert game.cmd is not None
    state = game.state
    direction = game.cmd.direction or ""
    angle = DIRVEC.get(direction)
    if game.flag("MIRROR-OPEN"):
        if angle is None or (state.mdir + 270) % 360 == angle:
            if north_south(state.mdir):
                return narrow_side(game)
            return box_exit(game, state.mdir < 180, True) or False
        return False
    if game.flag("WOOD-OPEN"):
        if angle is None or (state.mdir + 180) % 360 == angle:
            if room := box_exit(game, state.mdir != 0, True):
                game.tell("As you leave, the door swings shut.")
                game.set_flag("WOOD-OPEN", False)
                return room
        return False
    return False


# ---- describing the hallways ------------------------------------------------------------


def east_west_tell(game: Game, room: str) -> None:
    """EWTELL: a narrow room beside the box."""
    state = game.state
    east = room[3] == "E"
    first = 180 == state.mdir + (0 if east else 180)
    whole = state.mr1 if first else state.mr2
    game.tell(
        f"You are in a narrow room, whose {'west' if east else 'east'} wall is a large ", end=""
    )
    game.tell("mirror." if whole else "wooden panel\nwhich once contained a mirror.")
    if first and game.flag("MIRROR-OPEN"):
        game.tell(_string(game, "MIROPEN") if whole else _string(game, "PANOPEN"))
    game.tell("The opposite wall is solid rock.")


def _guards(game: Game, direction: str) -> str:
    return f"Somewhat to the {direction}{_string(game, 'GUARDSTR')}"


def look_to(
    game: Game,
    north_room: str | None,
    south_room: str | None = None,
    north_tell: str | bool = False,
    south_tell: str | bool = False,
    hall_tell: bool = True,
) -> bool:
    """LOOK-TO: what can be seen to the north and the south in a hallway: the guardians, the
    box if it is there, and where the corridor goes on."""
    state = game.state
    if hall_tell:
        game.tell(_string(game, "HALLWAY"))
    if north_tell is True:
        game.tell(_guards(game, "north"))
    elif isinstance(north_tell, str):
        game.tell(north_tell)
    if south_tell is True:
        game.tell(_guards(game, "south"))
    elif isinstance(south_tell, str):
        game.tell(south_tell)
    side: str | None = None
    north = False
    if north_room is not None and state.mloc == north_room:
        side, north = "north", True
        north_tell = True
    elif south_room is not None and state.mloc == south_room:
        side = "south"
        south_tell = True
    if side is not None:
        mdir = state.mdir
        first = (north and 180 < mdir < 359) or (not north and 0 < mdir < 179)
        whole = state.mr1 if first else state.mr2
        if north_south(mdir):
            game.tell(
                f"The {side} side of the room is divided by a wooden wall into small\n"
                f"hallways to the {side}east and {side}west."
            )
        else:
            game.tell(
                ("A large mirror fills the " if whole else "A large panel fills the ")
                + f"{side} side of the hallway."
            )
            if first and game.flag("MIRROR-OPEN"):
                game.tell(_string(game, "MIROPEN") if whole else _string(game, "PANOPEN"))
            if not whole:
                game.tell("The shattered pieces of a mirror cover the floor.")
    if hall_tell:
        if not north_tell and not south_tell:
            game.tell("The corridor continues north and south.")
        elif not north_tell:
            game.tell("The corridor continues north.")
        elif not south_tell:
            game.tell("The corridor continues south.")
    return True


@room_action("MRDF")
def mrd_room(game: Game, verb: str) -> bool:
    return verb == "LOOK" and look_to(game, "FDOOR", "MRG", False, True)


@room_action("MRCF")
def mrc_room(game: Game, verb: str) -> bool:
    return verb == "LOOK" and look_to(game, "MRG", "MRB", True)


@room_action("MRBF")
def mrb_room(game: Game, verb: str) -> bool:
    return verb == "LOOK" and look_to(game, "MRC", "MRA")


@room_action("MRAF")
def mra_room(game: Game, verb: str) -> bool:
    return verb == "LOOK" and look_to(game, "MRB", None, False, "A passage enters from the south.")


@room_action("MRCEW")
def mrc_narrow(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        east_west_tell(game, game.state.location)
        game.tell(_guards(game, "north"))
        return True
    return False


@room_action("MRBEW")
def mrb_narrow(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        east_west_tell(game, game.state.location)
        game.tell("To the north and south are large hallways.")
        return True
    return False


@room_action("MRAEW")
def mra_narrow(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        east_west_tell(game, game.state.location)
        game.tell("To the north is a large hallway.")
        return True
    return False


def eg_infested(game: Game, room: str) -> bool:
    """EG-INFESTED?: where the sword glows in the end game: near the guardians."""
    state = game.state
    return room == "MRG" or (state.mloc == "MRG" and room == "INMIR") or room in ("MRGE", "MRGW")


# ---- the guardians ----------------------------------------------------------------------


@room_action("GUARDIANS")
def guardians_room(game: Game, verb: str) -> bool:
    """GUARDIANS: the statues at the middle of the hall and the narrow rooms beside it: walking
    into their field of view, or touching them, is fatal."""
    if verb == "GO-IN":
        game.tell(_string(game, "GUARDKILL"))
        return jigs_up(game, "")
    if verb == "ATTAC":
        game.tell(_string(game, "GUARD-ATTACK"))
        return jigs_up(game, "")
    if verb == "HELLO":
        game.tell("The statues are impassive.")
        return True
    return False


@object_action("GUARDIANS")
def guardians(game: Game, cmd: Command) -> bool:
    return guardians_room(game, cmd.verb or "")


@object_action("WALL-FUNCTION")
def wall_function(game: Game, cmd: Command) -> bool:
    """WALL-FUNCTION: where there are no walls there is no wall to see; in the end game the box's
    wall cannot be pushed."""
    here = game.state.location
    if (
        game.flag("END-GAME")
        and north_south(game.state.mdir)
        and (mirror_direction(game, "NORTH", here) or mirror_direction(game, "SOUTH", here))
    ):
        if cmd.verb == "PUSH":
            game.tell("The structure won't budge.")
            return True
        return False
    if game.room_bit(here, "RNWALLBIT"):
        game.tell("I can't see any wall here.")
        return True
    return False


# ---- the mirror and its panel -----------------------------------------------------------


@object_action("MIRROR-FUNCTION")
def mirror_function(game: Game, cmd: Command) -> bool:
    state = game.state
    mirror = mirror_here(game, state.location)
    verb = cmd.verb
    if not mirror:
        game.tell("I see no mirror here.")
    elif verb in ("OPEN", "MOVE"):
        game.tell("I don't see a way to open the mirror here.")
    elif verb == "LKIN":
        if (mirror == 1 and state.mr1) or state.mr2:
            game.tell("A disheveled adventurer stares back at you.")
        else:
            game.tell("The mirror is broken into little pieces.")
    elif verb in ("POKE", "MUNG"):
        whole = state.mr1 if mirror == 1 else state.mr2
        if whole:
            if mirror == 1:
                state.mr1 = False
            else:
                state.mr2 = False
            game.tell(_string(game, "MIRBREAK"))
        else:
            game.tell(_string(game, "MIRBROKE"))
    elif (mirror == 1 and not state.mr1) or not state.mr2:
        game.tell("Shards of a broken mirror are dangerous to play with.")
    elif verb == "PUSH":
        game.tell(
            "The mirror is mounted on a wooden panel which moves slightly inward\n"
            "as you push, and back out when you let go.  The mirror feels fragile."
            if mirror == 1
            else "The mirror is unyielding, but seems rather fragile."
        )
    else:
        return False
    return True


@object_action("PANEL-FUNCTION")
def panel_function(game: Game, cmd: Command) -> bool:
    state = game.state
    mirror = mirror_here(game, state.location)
    verb = cmd.verb
    if not mirror:
        game.tell("I can't see a panel here.")
    elif verb in ("OPEN", "MOVE"):
        game.tell("I don't see a way to open the panel here.")
    elif verb in ("POKE", "MUNG"):
        whole = state.mr1 if mirror == 1 else state.mr2
        game.tell(_string(game, "PANELBREAK" if whole else "PANELBROKE"))
    elif verb == "PUSH":
        game.tell(
            "The wooden panel moves slightly inward as you push, and back out\nwhen you let go."
            if mirror == 1
            else "The panel is unyielding."
        )
    else:
        return False
    return True


# ---- the beam and the button ------------------------------------------------------------


def beam_stopped(game: Game) -> str | None:
    """BEAM-STOPPED?: what lies in the way of the red beam, if anything."""
    for object_id in game.contents_of(room_holder("MREYE")):
        if object_id != "RBEAM":
            return object_id
    return None


@room_action("MREYE-ROOM")
def mreye_room(game: Game, verb: str) -> bool:
    if verb != "LOOK":
        return False
    game.tell(
        "You are in a small room, with narrow passages exiting to the north\n"
        "and south.  A narrow red beam of light crosses the room at the north\n"
        "end, inches above the floor.",
        end="",
    )
    if (blocker := beam_stopped(game)) is not None:
        game.tell(
            "  The beam is stopped halfway across the\n"
            f"room by a {game.name(blocker)} lying on the floor."
        )
    else:
        game.tell("")
    look_to(game, "MRA", None, False, False, False)
    return True


@object_action("BEAM-FUNCTION")
def beam_function(game: Game, cmd: Command) -> bool:
    """BEAM-FUNCTION: putting something in the beam, or poking at it with something, leaves
    the thing lying on the floor and the beam broken."""
    here = game.state.location
    if cmd.verb in ("PUT", "POKE", "MUNG"):
        thing, beam = (cmd.prso, cmd.prsi) if cmd.verb == "PUT" else (cmd.prsi, cmd.prso)
        if thing is None or beam != "RBEAM":
            return False
        if thing in game.contents_of(PLAYER):
            game.remove(thing)
            game.insert(thing, room_holder(here))
            game.tell(f"The beam is now interrupted by a {game.name(thing)} lying on the floor.")
        elif thing in game.contents_of(room_holder(here)):
            game.tell(f"The {game.name(thing)} already breaks the beam.")
        else:
            game.tell(f"You can't break the beam with a {game.name(thing)}.")
        return True
    if cmd.verb == "TAKE" and cmd.prso == "RBEAM":
        game.tell("No doubt you have a bottle of moonbeams as well.")
        return True
    return False


@object_action("MRSWITCH")
def mirror_switch(game: Game, cmd: Command) -> bool:
    """MRSWITCH: the red button in the stone room opens the box's mirror for seven moves, if
    something is breaking the beam."""
    state = game.state
    here = state.location
    if cmd.verb == "PUSH":
        if game.flag("MRSWPUSH"):
            game.tell("The button is already depressed.")
        else:
            game.tell("The button becomes depressed.")
            if beam_stopped(game) is not None:
                game.clock_int("MRINT", 7, enable=True)
                game.set_flag("MRSWPUSH", True)
                game.set_flag("MIRROR-OPEN", True)
            else:
                game.tell("The button pops back out.")
        return True
    if cmd.verb == "C-INT":
        game.set_flag("MRSWPUSH", False)
        game.set_flag("MIRROR-OPEN", False)
        if mirror_here(game, here) == 1 or here == "INMIR":
            game.tell("The mirror quietly swings shut.")
        elif here == "MRANT":
            game.tell("The button pops back to its original position.")
        return True
    return False


# ---- inside the box ---------------------------------------------------------------------


@room_action("MAGIC-MIRROR")
def magic_mirror(game: Game, verb: str) -> bool:
    if verb != "LOOK":
        return False
    state = game.state
    mdir = state.mdir
    game.tell(_string(game, "INSIDE-MIRROR-1"), end="")
    if state.mloc == START_ROOM and mdir == 270:
        if state.poleup != 0:
            game.tell(
                "has been lifted out\n"
                "of a hole carved in the stone floor.  There is evidently enough\n"
                "friction to keep the pole from dropping back down."
            )
        else:
            game.tell("has been dropped\ninto a hole carved in the stone floor.")
    elif mdir in (0, 180):
        if state.poleup != 0:
            game.tell("is positioned above\nthe stone channel in the floor.")
        else:
            game.tell("has been dropped\ninto the stone channel incised in the floor.")
    else:
        game.tell("is resting on the\nstone floor.")
    game.tell(_string(game, "MIRROR-POLE-DESC") + LONGDIRS[mdir // 45] + ".")
    return True


@object_action("MPANELS")
def mirror_panels(game: Game, cmd: Command) -> bool:
    """MPANELS: pushing the painted walls turns the box, if the pole is out of its hole."""
    if cmd.verb != "PUSH":
        return False
    state = game.state
    if state.poleup != 0:
        if state.mloc == "MRG":
            game.tell("The movement of the structure alerts the Guardians.")
            jigs_up(game, _string(game, "GUARDKILL"))
        if cmd.prso in ("RDWAL", "YLWAL"):
            state.mdir = (state.mdir + 45) % 360
            game.tell("The structure rotates clockwise.")
        else:
            state.mdir = (state.mdir + 315) % 360
            game.tell("The structure rotates counterclockwise.")
        game.tell(f"The arrow on the compass rose now indicates {LONGDIRS[state.mdir // 45]}.")
        if game.flag("WOOD-OPEN"):
            game.set_flag("WOOD-OPEN", False)
            game.tell(WOOD_CLOSES)
    elif north_south(state.mdir):
        game.tell("The short pole prevents the structure from rotating.")
    else:
        game.tell("The structure shakes slightly but doesn't move.")
    return True


def box_move(game: Game, north: bool, room: str) -> None:
    """MIRMOVE: the box slides along the channel to the next hallway."""
    state = game.state
    pole_up = state.poleup != 0
    game.tell(
        f"The structure {'wobbles' if pole_up else 'slides'} {'north' if north else 'south'}"
        " and stops over another compass rose."
    )
    state.mloc = room
    if room == "MRG" and state.location == "INMIR":
        if pole_up:
            game.tell("The structure wobbles as it moves, alerting the Guardians.")
        elif not state.mr1 or not state.mr2:
            game.tell(
                "A Guardian notices a wooden structure creeping by, and his\n"
                "suspicions are aroused."
            )
        elif game.flag("MIRROR-OPEN") or game.flag("WOOD-OPEN"):
            game.tell(
                "A Guardian notices the open side of the structure, and his\n"
                "suspicions are aroused."
            )
        else:
            return
        jigs_up(game, _string(game, "GUARDKILL1"))


@object_action("MENDS")
def mirror_ends(game: Game, cmd: Command) -> bool:
    """MENDS: the short walls of the box (and the clock PININ that shuts the pine one): the oak
    one slides the box along the channel, the pine one is a door."""
    state = game.state
    if cmd.verb == "PUSH":
        if not north_south(state.mdir):
            game.tell("The structure rocks back and forth slightly but doesn't move.")
        elif cmd.prso == "OAKND":
            if (room := box_exit(game, state.mdir < 180)) is not None:
                box_move(game, state.mdir == 0, room)
            else:
                game.tell(
                    "The structure has reached the end of the stone channel and won't\nbudge."
                )
        else:
            game.tell("The pine wall swings open.")
            if (
                state.mloc == "MRG"
                or (state.mloc == "MRD" and state.mdir == 0)
                or (state.mloc == "MRC" and state.mdir == 180)
            ):
                game.tell("The pine door opens into the field of view of the Guardians.")
                jigs_up(game, _string(game, "GUARDKILL"))
            game.set_flag("WOOD-OPEN", True)
            game.clock_int("PININ", 5, enable=True)
        return True
    if cmd.verb == "C-INT":
        if game.flag("WOOD-OPEN"):
            game.set_flag("WOOD-OPEN", False)
            game.tell(WOOD_CLOSES)
        return True
    return False


@object_action("SHORT-POLE")
def short_pole(game: Game, cmd: Command) -> bool:
    state = game.state
    pole = state.poleup
    if cmd.verb == "RAISE":
        if pole == 2:
            game.tell("The pole cannot be raised further.")
        else:
            state.poleup = 2
            game.tell("The pole is now slightly above the floor.")
        return True
    if cmd.verb in ("PUSH", "LOWER"):
        if pole == 0:
            game.tell("The pole cannot be lowered further.")
        elif north_south(state.mdir):
            game.tell("The pole is lowered into the channel.")
            state.poleup = 0
        elif state.mdir == 270 and state.mloc == "MRB":
            state.poleup = 0
            game.tell("The pole is lowered into the stone hole.")
        elif pole == 1:
            game.tell("The pole is already resting on the floor.")
        else:
            state.poleup = 1
            game.tell("The pole now rests on the stone floor.")
        return True
    return False
