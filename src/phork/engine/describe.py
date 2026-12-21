"""Room and object descriptions: ROOM-INFO, LONG-DESC-OBJ, PRINT-CONT and friends (rooms.mud)."""

from __future__ import annotations

from phork.engine.actors import actor_holder
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.model import PLAYER, object_holder, room_holder

INDENT = ""  # INDENTSTR: the top-level indent is empty; nested containers add one space each
TROPHY_CASE = "TCASE"
PLAYER_OBJECT = "#####"  # the "cretin" that stands for the player, WINOBJ in the source


def describable(game: Game, object_id: str) -> bool:
    return not game.bit(object_id, "NDESCBIT")


def print_contents(game: Game, object_ids: list[str]) -> str:
    """PRINT-CONTENTS: "a lamp", "a lamp, and a bottle", "a lamp, a bottle, and a sack"."""
    parts: list[str] = []
    for i, oid in enumerate(object_ids):
        remaining = len(object_ids) - i
        separator = ", " if remaining > 2 else ", and " if remaining == 2 else ""
        parts.append(f"a {game.name(oid)}{separator}")
    return "".join(parts)


def long_desc_obj(
    game: Game, object_id: str, full: int | None, fullq: bool, first: bool, tail: str = ""
) -> bool:
    """LONG-DESC-OBJ: ODESCO while untouched, else ODESC1, else a generic line."""
    if not full and (game.flag("SUPER-BRIEF") or (not fullq and game.flag("BRIEF"))):
        # brief: one line to introduce the list, then "a lamp" for each object
        if first:
            game.tell("You can see:")
        game.tell("a " + game.name(object_id) + tail)
        return True
    first_desc = game.prop(object_id, "ODESCO")
    long_desc = game.prop(object_id, "ODESC1")
    touched = game.bit(object_id, "TOUCHBIT")
    if full == 1:
        if first_desc and not touched:
            text = first_desc
        elif long_desc:
            text = long_desc
        else:
            text = f"There is a {game.name(object_id)} here."
    else:
        text = long_desc if touched or not first_desc else first_desc
    if not text:
        return False
    assert isinstance(text, str)
    game.tell(text + tail)
    return True


def print_cont(game: Game, object_id: str, indent: str, case: bool = True) -> None:
    """PRINT-CONT: list what an open or transparent container holds."""
    contents = game.contents_of(object_holder(object_id))
    if not contents:
        return
    in_vehicle = game.state.vehicle is not None
    listed = False
    also = False
    if game.flag("SUPER-BRIEF") or object_id == TROPHY_CASE:
        listed = True
    else:
        for inner in contents:
            if in_vehicle and inner == PLAYER_OBJECT:
                continue
            if (
                game.bit(inner, "OVISON")
                and not game.bit(inner, "TOUCHBIT")
                and (first_desc := game.prop(inner, "ODESCO")) is not None  # "" counts, in MDL
            ):
                also = True
                assert isinstance(first_desc, str)
                game.tell(first_desc)
                if game.see_inside(inner):
                    print_cont(game, inner, indent + " ")
            else:
                listed = True

    if object_id == TROPHY_CASE:
        if not case:
            return
        if listed:
            game.tell("Your collection of treasures consists of:")
    elif listed and not (len(contents) == 1 and contents[0] == PLAYER_OBJECT):
        game.tell(indent, end="")
        game.tell(f"The {game.name(object_id)} {'also contains:' if also else 'contains:'}")
    else:
        return

    if listed:
        for inner in contents:
            if in_vehicle and inner == PLAYER_OBJECT:
                continue
            if game.bit(inner, "OVISON") and describable(game, inner) and game.name(inner):
                game.tell(f"{indent} A {game.name(inner)}")
            if game.see_inside(inner):
                print_cont(game, inner, indent + " ")


def _examine(game: Game, object_id: str, cmd: Command) -> None:
    if game.object_action(cmd):
        return
    text = game.prop(object_id, "OREAD")
    if text:
        assert isinstance(text, str)
        game.tell(text)
    else:
        game.tell(f"I see nothing special about the {game.name(object_id)}.")


def room_info(game: Game, full: int | None = None, cmd: Command | None = None) -> bool:
    """ROOM-INFO. `full` is None for the automatic description on entering a room, and a bit
    set for the commands: 1 describes objects, 2 the room, 3 both (LOOK)."""
    room = game.room
    vehicle = game.state.vehicle
    fullq = room.id not in game.state.seen_rooms
    describe_room = full is None or bool(full & 2)
    if game.cmd is not None and game.cmd.direction is not None:
        game.fromdir = game.cmd.direction

    if describe_room:
        if game.state.location != game.player_room:
            # an actor walked somewhere the player is not
            game.tell("Done.")
            if game.cmd is not None:
                game.cmd.verb = "GO-IN"
            return True
        if cmd is not None and cmd.prso is not None:
            _examine(game, cmd.prso, cmd)
            return True
        if not game.lit():
            game.tell("It is pitch black.  You are likely to be eaten by a grue.")
            return False
        game.tell(room.name)
        skip_long = (full is None and game.flag("SUPER-BRIEF")) or (
            not fullq and full is None and (game.flag("BRIEF") or game.prob(80))
        )
        if skip_long:
            pass
        elif not room.description and room.action is not None:
            game.apply_room_action(room.id, "LOOK")
            game.perform_done()
        else:
            assert room.description is not None
            game.tell(room.description)
        game.state.seen_rooms.add(room.id)
        if vehicle is not None:
            game.tell(f"You are in the {game.name(vehicle)}.")

    if not game.lit():
        game.tell("I can't see anything.")
    elif (full is None and not game.flag("NO-OBJ-PRINT")) or (full is not None and full & 1):
        first = True
        for oid in list(game.contents_of(room_holder(room.id))):
            if not game.bit(oid, "OVISON"):
                continue
            if not ((full is not None and full == 1) or describable(game, oid)):
                continue
            tail = " [in the room]" if vehicle is not None else ""
            if oid != vehicle and long_desc_obj(game, oid, full, fullq, first, tail):
                first = False
            if game.bit(oid, "ACTORBIT"):
                inventory(game, actor=oid)
            elif game.see_inside(oid):
                brief = game.flag("SUPER-BRIEF") or game.flag("BRIEF")
                print_cont(game, oid, INDENT, True if full else not brief)

    if full is None and room.action is not None:
        game.apply_room_action(room.id, "GO-IN")
        game.perform_done(clear_object=False)
    return True


def inventory(game: Game, actor: str | None = None) -> bool:
    """INVENT: what the player, or an actor (by default the one acting), carries."""
    actor = actor or game.winner
    holder = PLAYER if actor is None or actor == game.winner else actor_holder(actor)
    listed = False
    for oid in game.contents_of(holder):
        if not game.bit(oid, "OVISON"):
            continue
        if not listed:
            if actor is None:
                game.tell("You are carrying:")
            else:
                game.tell(f"The {game.name(actor)} is carrying:")
            listed = True
        game.tell(f"A {game.name(oid)}", end="")
        inner = game.contents_of(object_holder(oid))
        if inner and game.see_inside(oid):
            game.tell(" with ", end="")
            game.tell(print_contents(game, inner), end="")
        game.tell("")
    if not listed and actor is None:
        game.tell("You are empty handed.")
    return True
