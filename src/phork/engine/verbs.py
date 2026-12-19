"""Verb routines ported from rooms.mud and act1.mud. Importing this module registers them.

Each function is named for the MDL routine it ports; a handler returns True when the
command "won", which lets the room action run afterwards.
"""

from __future__ import annotations

from phork.engine import registry
from phork.engine.death import jigs_up, score
from phork.engine.describe import PLAYER_OBJECT, inventory, print_contents, room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import MissingAction, verb
from phork.model import PLAYER, object_holder, room_holder

LOAD_MAX = 100  # <SETG LOAD-MAX 100>; the strength bonus is under one point and ignored


def need_object(cmd: Command) -> str:
    """The syntax tables make the parser ask for a missing object ("Take what?"), so a verb that
    needs one only gets here without it when the parser is told not to guess (the dead)."""
    if cmd.prso is None:
        raise MissingAction(f"orphaned command: {cmd.verb} without an object")
    return cmd.prso


def _container_of(game: Game, object_id: str) -> str | None:
    holder = game.holder_of(object_id)
    return holder[2:] if holder is not None and holder.startswith("O:") else None


def _name(game: Game, object_id: str) -> str:
    return game.obj(object_id).name


# ---- movement ---------------------------------------------------------------------------


def nogo(game: Game, message: str | None, direction: str | None) -> None:
    """NOGO"""
    game.state.parse_cont = None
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


@verb("WALK")
def walk(game: Game, cmd: Command) -> bool:
    """WALK: leave by an exit. An exit action returns a room (go there), another true value
    (it handled the move itself) or false (fall back on the exit's flag or door)."""
    here = game.room  # "walk mailbox" names no direction, so there is no exit to take
    exit_ = here.exits.get(cmd.direction or "")
    destination: str | None = None
    message: str | None = None
    handled = False

    if exit_ is not None:
        if exit_.kind in ("conditional", "door"):
            result: str | bool = False
            if exit_.action is not None:
                result = run_exit_action(game, exit_.action, here.id, cmd.direction)
            if isinstance(result, str):
                destination = result
            elif result:
                handled = True
            elif exit_.kind == "conditional":
                destination = exit_.to if game.flag(exit_.flag or "") else None
            else:
                assert exit_.door is not None
                destination = exit_.to if game.bit(exit_.door, "OPENBIT") else None
            if destination is None:
                if exit_.kind == "door":
                    assert exit_.door is not None
                    key = game.door_key(exit_.door, here.id, exit_.to or "")
                    message = game.state.door_strings.get(key, exit_.message)
                else:
                    message = exit_.message
        elif exit_.kind == "room":
            destination = exit_.to
        else:
            message = exit_.message

    if destination is not None and (game.lit() or game.lit(destination)):
        return game.goto(destination) and room_info(game)
    dark = not game.lit()
    if dark and game.prob(25, 50):
        told_where = handled or (
            destination is not None and exit_ is not None and exit_.kind != "room"
        )
        if not told_where:
            if exit_ is not None:
                nogo(game, message, cmd.direction)
            else:
                game.state.parse_cont = None
                game.tell("You can't go that way.")
        return not told_where  # with NL set the COND has no value: no room action
    elif exit_ is None:
        if dark:
            return jigs_up(game, "Oh, no!  You walked into the slavering fangs of a lurking grue.")
        nogo(game, None, cmd.direction)
    elif dark:
        return jigs_up(game, "Oh, no!  A fearsome grue slithered into the room and devoured you.")
    elif handled:
        game.state.parse_cont = None
    else:
        nogo(game, message, cmd.direction)
    return True


def run_exit_action(game: Game, name: str, room_id: str, direction: str | None) -> str | bool:
    action = registry.EXIT_ACTIONS.get(name)
    if action is None:
        raise MissingAction(f"exit action {name} ({room_id} {direction})")
    return action(game)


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


@verb("SCORE")
def score_verb(game: Game, cmd: Command) -> bool:
    score(game)
    return True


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


def take_routine(game: Game, cmd: Command, announce: bool = True) -> bool:
    """TAKE, with its TAKE? argument: PUTTER takes without saying "Taken."."""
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
    if prso == game.state.vehicle:
        game.tell("You are in it, loser!")
        return False
    if not game.bit(prso, "TAKEBIT"):
        if not game.apply_object(prso, cmd):
            game.tell(game.pick_one("YUKS"))
        return False
    if getter or prso in room_ids:
        # the strength term is <FIX <* </ 1.0 .LOAD-MAX> <ASTRENGTH .WIN>>>: a wound lowers it
        load_max = LOAD_MAX + int(1.0 / LOAD_MAX * game.state.strength)
        carrying_container = container is not None and container in inventory_ids
        if not carrying_container:
            load = game.weight(inventory_ids)
            load += game.weight(game.contents_of(object_holder(prso))) + game.int_prop(
                prso, "OSIZE"
            )
            if load > load_max:
                game.tell("Your load is too heavy.  You will have to leave something behind.")
                game.state.parse_cont = None
                return False
        if not game.apply_object(prso, cmd):
            game.remove(prso)
            game.take_object(prso)
            game.score_obj(prso)
            if announce:
                game.tell("Taken.")
        return True
    if prso in inventory_ids:
        game.tell("You already have it.")
        return True
    return False


@verb("TAKE")
def take(game: Game, cmd: Command) -> bool:
    return take_routine(game, cmd)


@verb("DROP", "GIVE", "POUR", "THROW")
def dropper(game: Game, cmd: Command) -> bool:
    """DROPPER: also the routine behind give, pour and throw."""
    prso = need_object(cmd)
    vehicle = game.state.vehicle
    if prso == vehicle:
        return game.perform_verb("DISEM", prso)
    if game.bit(prso, "NO-CHECK-BIT"):
        return game.object_action(cmd)
    inventory_ids = game.contents_of(PLAYER)
    container = _container_of(game, prso)
    getter = container is not None and container in inventory_ids
    if not (getter or prso in inventory_ids):
        game.tell("You are not carrying that.")
        return True
    if vehicle is not None:
        # inside a vehicle things are put into it rather than dropped
        verb_id = cmd.verb
        cmd.prso, cmd.prsi = prso, vehicle
        put_routine(game, cmd, objact=False)
        cmd.prsi, cmd.verb = None, verb_id
        game.object_action(cmd)
        return True
    if getter:
        assert container is not None
        if not game.bit(container, "OPENBIT"):
            game.tell(f"The {_name(game, container)} is closed.")
            return True  # a bare <RETURN> returns T
    game.remove(prso)
    game.insert(prso, room_holder(game.state.location))
    if game.object_action(cmd):
        return True
    if cmd.verb == "DROP":
        game.tell("Dropped.")
    elif cmd.verb == "THROW":
        game.tell("Thrown.")
    else:
        return False  # giving or pouring with nothing to say: the final COND has no value
    return True


def _in_room_directly(game: Game, object_id: str) -> bool:
    """Lying in the room, or in a container (or a container in one) that does."""
    here = room_holder(game.state.location)
    holder = game.holder_of(object_id)
    for _ in range(3):
        if holder == here:
            return True
        if holder is None or not holder.startswith("O:"):
            return False
        holder = game.holder_of(holder[2:])
    return False


@verb("PUT")
def putter(game: Game, cmd: Command) -> bool:
    return put_routine(game, cmd)


def put_routine(game: Game, cmd: Command, objact: bool = True) -> bool:
    """PUTTER: `objact` is false when DROPPER calls it, which runs the object's action itself.
    Like the source it works on the current command, changing its verb and objects as it goes."""
    prso = need_object(cmd)
    prsi = cmd.prsi
    if game.bit(prso, "NO-CHECK-BIT"):
        return game.object_action(cmd)
    if prsi is None:
        raise MissingAction("PUT without an indirect object")
    if game.obj(prso).scope == "global" or game.obj(prsi).scope == "global":
        if game.object_action(cmd):
            return True
        game.tell("Nice try.")
        return True
    if (
        game.bit(prsi, "OPENBIT")
        or game.bit(prsi, "DOORBIT")
        or game.bit(prsi, "CONTBIT")
        or game.bit(prsi, "VEHBIT")
    ):
        can, crock = prsi, prso
    else:
        game.tell("I can't do that.")
        return False
    if not game.bit(can, "OPENBIT"):
        game.tell("I can't reach inside.")
        return False
    if can == crock:
        game.tell("How can you do that?")
        return False
    if _container_of(game, crock) == can:
        game.tell(f"The {_name(game, crock)} is already in the ", end="")
        game.tell(_name(game, can))
        return True
    if _container_of(game, can) == crock:
        # the container is inside the thing being put into it: take the container out first
        if not game.perform_verb("TAKE", can):
            return False
    if game.weight(game.contents_of(object_holder(can))) + game.weight(
        game.contents_of(object_holder(crock))
    ) + game.int_prop(crock, "OSIZE") > game.int_prop(can, "OCAPAC"):
        if can == game.state.vehicle:
            game.tell(f"There isn't enough room in the {_name(game, can)}.")
        else:
            game.tell("It won't fit.")
        return False
    holder = _container_of(game, crock)
    if _in_room_directly(game, crock):
        saved, game.cmd = game.cmd, Command(verb="TAKE", prso=crock)
        try:
            took = take_routine(game, game.cmd, announce=False)
        finally:
            game.cmd = saved
        if not took:
            cmd.verb, cmd.prso, cmd.prsi = "PUT", crock, can
            return False
    elif holder is not None:
        game.score_obj(crock)
        game.remove(crock)
        game.take_object(crock)
    cmd.verb, cmd.prso, cmd.prsi = "PUT", crock, can
    if objact and game.object_action(cmd):
        return True
    game.remove(crock)
    game.insert(crock, object_holder(can))
    game.tell("Done.")
    return True


# ---- boarding vehicles ------------------------------------------------------------------


@verb("BOARD")
def board(game: Game, cmd: Command) -> bool:
    """BOARD"""
    prso = need_object(cmd)
    name = _name(game, prso)
    if game.bit(prso, "VEHBIT"):
        if prso not in game.contents_of(room_holder(game.state.location)):
            game.tell(f"The {name} must be on the ground to be boarded.")
        elif game.state.vehicle is not None:
            game.tell(f"You are already in the {name}, cretin!")
        elif not game.object_action(cmd):
            game.tell(f"You are now in the {name}.")
            game.state.vehicle = prso
            game.insert(PLAYER_OBJECT, object_holder(prso))
            return True
    else:
        game.tell(f"I suppose you have a theory on boarding a {name}.")
    game.state.parse_cont = None
    return True


@verb("DISEM")
def unboard(game: Game, cmd: Command) -> bool:
    """UNBOARD"""
    prso = need_object(cmd)
    if game.state.vehicle == prso:
        if game.object_action(cmd):
            pass
        elif game.room_bit(game.state.location, "RLANDBIT"):
            game.tell("You are on your own feet again.")
            game.state.vehicle = None
            game.remove(PLAYER_OBJECT)
        else:
            game.tell("You realize, just in time, that disembarking here would probably be\nfatal.")
            game.state.parse_cont = None
    else:
        game.tell("You aren't in that!")
        game.state.parse_cont = None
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
