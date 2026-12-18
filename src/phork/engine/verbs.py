"""Verb routines ported from rooms.mud and act1.mud. Importing this module registers them.

Each function is named for the MDL routine it ports; a handler returns True when the
command "won", which lets the room action run afterwards.
"""

from __future__ import annotations

from phork.engine.describe import inventory, print_contents, room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import MissingAction, verb
from phork.model import PLAYER, object_holder, room_holder

LOAD_MAX = 100  # <SETG LOAD-MAX 100>; the strength bonus is under one point and ignored


def need_object(cmd: Command) -> str:
    """Verbs that need an object ask "What do you want to ...?"; that prompt is not ported."""
    if cmd.prso is None:
        raise MissingAction(f"orphaned command: {cmd.verb} without an object")
    return cmd.prso


def _container_of(game: Game, object_id: str) -> str | None:
    holder = game.holder_of(object_id)
    return holder[2:] if holder is not None and holder.startswith("O:") else None


def _name(game: Game, object_id: str) -> str:
    return game.obj(object_id).name


# ---- movement ---------------------------------------------------------------------------


def nogo(game: Game, message: str | None, direction: str) -> None:
    """NOGO"""
    if message:
        game.tell(message)
    elif not game.room_bit(game.state.location, "RNWALLBIT"):
        if direction == "UP":
            game.tell("There is no way up.")
        elif direction == "DOWN":
            game.tell("There is no way down.")
        else:
            game.tell("There is a wall there.")
    else:
        game.tell("You can't go that way.")


def goto(game: Game, room_id: str) -> bool:
    """GOTO"""
    if not game.room_bit(room_id, "RLANDBIT"):
        if not game.world.rooms[room_id].flags:
            game.tell(
                "\t\tHalt! Excavation in Progress!\n\t    Frobozz Magic Implementation Company"
            )
        else:
            game.tell("You can't go there without a vehicle.")
        return False
    game.state.location = room_id
    game.score_room(room_id)
    return True


@verb("WALK")
def walk(game: Game, cmd: Command) -> bool:
    """WALK: leave by an exit. Exit action routines and death by grue are not ported."""
    if cmd.direction is None:
        raise MissingAction("WALK to an object")
    here = game.room
    exit_ = here.exits.get(cmd.direction)
    destination: str | None = None
    message: str | None = None

    if exit_ is not None:
        if exit_.action is not None:
            raise MissingAction(f"exit action {exit_.action} ({here.id} {cmd.direction})")
        if exit_.kind == "room":
            destination = exit_.to
        elif exit_.kind == "conditional":
            if game.flag(exit_.flag or ""):
                destination = exit_.to
            else:
                message = exit_.message
        elif exit_.kind == "door":
            assert exit_.door is not None
            if game.bit(exit_.door, "OPENBIT"):
                destination = exit_.to
            else:
                message = exit_.message
        else:
            message = exit_.message

    if destination is not None and (game.lit() or game.lit(destination)):
        return goto(game, destination) and room_info(game)
    dark = not game.lit()
    if dark and game.prob(25, 50):
        if exit_ is not None:
            nogo(game, message, cmd.direction)
        else:
            game.tell("You can't go that way.")
    elif dark:
        # JIGS-UP: the grue's victim message, then the death and reincarnation routine
        raise MissingAction("JIGS-UP: eaten by a grue")
    else:
        nogo(game, message, cmd.direction)
    return True


# ---- looking ----------------------------------------------------------------------------


@verb("LOOK")
def look(game: Game, cmd: Command) -> bool:
    """ROOM-DESC"""
    return room_info(game, 3)


@verb("EXAMI", "LKAT")
def examine(game: Game, cmd: Command) -> bool:
    """ROOM-INFO applied to an object"""
    need_object(cmd)
    return room_info(game, 3 if cmd.verb == "LKAT" else None, cmd)


@verb("INVEN")
def invent(game: Game, cmd: Command) -> bool:
    return inventory(game)


@verb("READ")
def reader(game: Game, cmd: Command) -> bool:
    """READER"""
    prso = need_object(cmd)
    if not game.lit():
        game.tell("It is impossible to read in the dark.")
    elif cmd.prsi is not None and not game.bit(cmd.prsi, "TRANSBIT"):
        game.tell(f"How does one look through a {_name(game, cmd.prsi)}?")
    elif game.object_action(cmd):
        pass
    elif not game.bit(prso, "READBIT"):
        game.tell(f"How can I read a {_name(game, prso)}?")
    else:
        text = game.prop(prso, "OREAD")
        if not isinstance(text, str):
            raise MissingAction(f"OREAD of {prso} is not a plain string")
        game.tell(text)
    return True


# ---- taking and dropping ----------------------------------------------------------------


@verb("TAKE")
def take(game: Game, cmd: Command) -> bool:
    """TAKE"""
    prso = need_object(cmd)
    if game.bit(prso, "NO-CHECK-BIT") or game.obj(prso).scope == "global":
        return game.object_action(cmd)

    container = _container_of(game, prso)
    getter = container is not None
    inventory_ids = game.contents_of(PLAYER)
    room_ids = game.contents_of(room_holder(game.state.location))

    if cmd.prsi is not None and cmd.prsi != container:
        game.tell("It's not in that!")
        return True
    if not game.bit(prso, "TAKEBIT"):
        if not game.apply_object(prso, cmd):
            game.tell(game.pick_one("YUKS"))
        return False
    if getter or prso in room_ids:
        carrying_container = container is not None and container in inventory_ids
        if not carrying_container:
            load = game.weight(inventory_ids)
            load += game.weight(game.contents_of(object_holder(prso))) + game.int_prop(
                prso, "OSIZE"
            )
            if load > LOAD_MAX:
                game.tell("Your load is too heavy.  You will have to leave something behind.")
                return False
        if not game.apply_object(prso, cmd):
            game.remove(prso)
            game.take_object(prso)
            game.score_obj(prso)
            game.tell("Taken.")
        return True
    if prso in inventory_ids:
        game.tell("You already have it.")
        return True
    return True


@verb("DROP")
def dropper(game: Game, cmd: Command) -> bool:
    """DROPPER"""
    prso = need_object(cmd)
    if game.bit(prso, "NO-CHECK-BIT"):
        return game.object_action(cmd)
    inventory_ids = game.contents_of(PLAYER)
    container = _container_of(game, prso)
    getter = container is not None and container in inventory_ids
    if not (getter or prso in inventory_ids):
        game.tell("You are not carrying that.")
        return True
    if getter:
        assert container is not None
        if not game.bit(container, "OPENBIT"):
            game.tell(f"The {_name(game, container)} is closed.")
            return False
    game.remove(prso)
    game.insert(prso, room_holder(game.state.location))
    if not game.object_action(cmd):
        game.tell("Dropped.")
    return True


# ---- opening and closing ----------------------------------------------------------------


@verb("OPEN")
def opener(game: Game, cmd: Command) -> bool:
    """OPENER"""
    prso = need_object(cmd)
    if game.object_action(cmd):
        return True
    name = _name(game, prso)
    if not game.bit(prso, "CONTBIT"):
        game.tell(f"You must tell me how to do that to a {name}.")
    elif game.int_prop(prso, "OCAPAC") != 0:
        if game.bit(prso, "OPENBIT"):
            game.tell("It is already open.")
        else:
            game.set_bit(prso, "OPENBIT")
            contents = game.contents_of(object_holder(prso))
            if not contents or game.bit(prso, "TRANSBIT"):
                game.tell("Opened.")
            else:
                game.tell(f"Opening the {name} reveals {print_contents(game, contents)}.")
    else:
        game.tell(f"The {name} cannot be opened.")
    return True


@verb("CLOSE")
def closer(game: Game, cmd: Command) -> bool:
    """CLOSER"""
    prso = need_object(cmd)
    if game.object_action(cmd):
        return True
    name = _name(game, prso)
    if not game.bit(prso, "CONTBIT"):
        game.tell(f"You must tell me how to do that to a {name}.")
    elif game.int_prop(prso, "OCAPAC") != 0:
        if game.bit(prso, "OPENBIT"):
            game.clear_bit(prso, "OPENBIT")
            game.tell("Closed.")
        else:
            game.tell("It is already closed.")
    else:
        game.tell("You cannot close that.")
    return True


# ---- moving things and light ------------------------------------------------------------


@verb("MOVE")
def move(game: Game, cmd: Command) -> bool:
    """MOVE: only objects lying directly in the room can be moved."""
    prso = need_object(cmd)
    name = _name(game, prso)
    if prso in game.contents_of(room_holder(game.state.location)):
        if game.object_action(cmd):
            pass
        elif game.bit(prso, "TAKEBIT"):
            game.tell(f"Moving the {name} reveals nothing.")
        else:
            game.tell(f"You can't move the {name}.")
    else:
        game.tell("I can't get to that to move it.")
    return True


@verb("TRNON", "LIGHT")
def lamp_on(game: Game, cmd: Command) -> bool:
    """LAMP-ON"""
    prso = need_object(cmd)
    if game.object_action(cmd):
        return True
    if not (game.bit(prso, "LIGHTBIT") and prso in game.contents_of(PLAYER)):
        game.tell("You can't turn that on.")
        return True
    if game.bit(prso, "ONBIT"):
        game.tell("It is already on.")
    else:
        game.set_bit(prso, "ONBIT")
        game.tell(f"The {_name(game, prso)} is now on.")
    return True


@verb("TRNOF")
def lamp_off(game: Game, cmd: Command) -> bool:
    """LAMP-OFF"""
    prso = need_object(cmd)
    if game.object_action(cmd):
        return True
    if not (game.bit(prso, "LIGHTBIT") and prso in game.contents_of(PLAYER)):
        game.tell("You can't turn that off.")
        return True
    if not game.bit(prso, "ONBIT"):
        game.tell("It is already off.")
    else:
        game.clear_bit(prso, "ONBIT")
        game.tell(f"The {_name(game, prso)} is now off.")
        if not game.lit():
            game.tell("It is now pitch black.")
    return True
