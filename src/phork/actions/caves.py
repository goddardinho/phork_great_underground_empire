"""The carousel and magnet rooms and the coal chute: rooms whose exits do something other than
lead to one place (act1.mud, act3.mud, act4.mud). Importing this module registers them."""

from __future__ import annotations

from phork.engine.bunch import valuables_and_co
from phork.engine.death import jigs_up
from phork.engine.describe import PLAYER_OBJECT, room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import exit_action, object_action, room_action, verb
from phork.model import room_holder


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


@room_action("CAROUSEL-ROOM")
def carousel_room(game: Game, verb: str) -> bool:
    if verb == "GO-IN" and game.flag("CAROUSEL-ZOOM"):
        return jigs_up(game, _string(game, "SPINDIZZY"))
    if verb == "LOOK":
        game.tell("You are in a circular room with passages off in eight directions.")
        if not game.flag("CAROUSEL-FLIP"):
            game.tell("Your compass needle spins wildly, and you can't get your bearings.")
        return True
    return False


@exit_action("CAROUSEL-EXIT")
def carousel_exit(game: Game) -> str | bool:
    """CAROUSEL-EXIT: while the room spins, every way out is a random one."""
    if game.flag("CAROUSEL-FLIP"):
        return False
    game.tell("Unfortunately, it is impossible to tell directions in here.")
    return carousel_out(game)


@exit_action("CAROUSEL-OUT")
def carousel_out(game: Game) -> str | bool:
    """CAROUSEL-OUT: one of the first eight exits, picked at random; if it is a conditional
    exit its room is where you go, whether or not its flag is set."""
    exits = list(game.room.exits.values())
    chosen = exits[game.rng.randrange(8)]
    return chosen.to or False if chosen.kind == "conditional" else False


@room_action("MAGNET-ROOM")
def magnet_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(
            "You are in a room with a low ceiling which is circular in shape. \n"
            "There are exits to the east and the southeast."
        )
        return True
    if verb == "GO-IN" and game.flag("CAROUSEL-FLIP"):
        if game.flag("CAROUSEL-ZOOM"):
            return jigs_up(game, _string(game, "SPINROBOT" if game.winner else "SPINDIZZY"))
        game.tell("As you enter, your compass starts spinning wildly.")
    return False


@exit_action("MAGNET-ROOM-EXIT")
def magnet_room_exit(game: Game) -> str | bool:
    direction = game.cmd.direction if game.cmd is not None else None
    if game.flag("CAROUSEL-FLIP"):
        game.tell("You cannot get your bearings...")
        return "CMACH" if game.prob(50) else "ALICE"
    if direction == "EAST":
        return "CMACH"
    if direction in ("SE", "EXIT"):
        return "ALICE"
    return False


@room_action("CMACH-ROOM")
def cmach_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "CMACH-DESC"))
        return True
    return False


@exit_action("SLIDE-EXIT")
def slide_exit(game: Game) -> str | bool:
    """SLIDE-EXIT: down the rope tied to the timbers is a slow slide; otherwise the chute."""
    if game.state.timber_tie is not None:
        game.tell(_string(game, "SLIPPERY"))
        weight = max(game.weight(game.contents_of("PLAYER")), 1)  # MDL would divide by zero
        game.clock_int("SLDIN", max(100 // weight, 2), enable=True)
        return "SLID1"
    return "CELLA"


def go_and_look(game: Game, room: str) -> None:
    """GO&LOOK: go there and describe it in full, without counting the room as seen."""
    seen = room in game.state.seen_rooms
    game.goto(room)
    room_info(game, 3)
    if not seen:
        game.state.seen_rooms.discard(room)


@object_action("SLIDE-CINT")
def slide_cint(game: Game, cmd: Command) -> bool:
    """SLIDE-CINT: the rope slips from your grasp."""
    here = game.state.location
    if here == "SLIDE" or "SLID" not in here:
        return False
    game.tell("The rope slips from your grasp and you tumble to the cellar.")
    go_and_look(game, "CELLA")
    return True


@room_action("SLIDE-ROOM")
def slide_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "SLIDE-DESC"))
        if (tie := game.state.timber_tie) is not None:
            game.tell(
                f"A {game.name(tie)} is lying on the ground here.  Tied to it is a piece\n"
                "of rope, which is dangling down the slide."
            )
        return True
    return False


def slider(game: Game, object_id: str) -> None:
    """SLIDER: whatever lies on the slide falls to the cellar."""
    if not game.bit(object_id, "TAKEBIT"):
        game.tell(game.pick_one("YUKS"))
        return
    game.tell(f"The {game.name(object_id)} falls through the slide and is gone.")
    game.remove(object_id)
    if object_id != "WATER":
        game.insert(object_id, room_holder("CELLA"))


@object_action("SLIDE-FUNCTION")
def slide_function(game: Game, cmd: Command) -> bool:
    """SLIDE-FUNCTION: the chute itself; you, or anything you put in it, ends up in the cellar."""
    if cmd.verb == "GTHRO" or (cmd.verb == "PUT" and cmd.prso == PLAYER_OBJECT):
        game.tell("You tumble down the slide....")
        go_and_look(game, "CELLA")
        return True
    if cmd.verb == "PUT":
        assert cmd.prso is not None
        if cmd.prso == game.state.timber_tie:
            game.state.timber_tie = None
        if game.bit(cmd.prso, "TAKEBIT") and cmd.prso in ("VALUA", "EVERY"):
            return valuables_and_co(game, cmd)
        slider(game, cmd.prso)
        return True
    return False


@room_action("INSLIDE")
def inslide(game: Game, verb: str) -> bool:
    """INSLIDE: in the slide itself, everything on the floor falls."""
    for object_id in list(game.contents_of(room_holder(game.state.location))):
        slider(game, object_id)
    return False


@room_action("SLEDG-ROOM")
def sledg_room(game: Game, verb: str) -> bool:
    """SLEDG-ROOM: the ledge at the bottom of the slide solves the puzzle."""
    if verb == "GO-IN":
        game.set_flag("SLIDE-SOLVE", True)
        game.clock_disable("SLDIN")
    return False


# ---- the rope and the dome ----------------------------------------------------------------


def rope_away(game: Game, room: str) -> None:
    """ROPE-AWAY: the rope hangs where it was tied; if it was carried it is put down there."""
    game.set_bit("ROPE", "CLIMBBIT")
    game.set_bit("ROPE", "NDESCBIT")
    holder = game.holder_of("ROPE") or ""
    if not holder.startswith("R:"):
        game.remove("ROPE")
        game.insert("ROPE", room_holder(room))


@object_action("ROPE-FUNCTION")
def rope_function(game: Game, cmd: Command) -> bool:
    state = game.state
    here = state.location
    tied_to = state.timber_tie
    verb = cmd.verb
    prsi = cmd.prsi
    if here != "DOME" and prsi is not None and prsi not in ("OTIMB", "COFFI") and here != "SLIDE":
        game.set_flag("DOME-FLAG", False)
        state.timber_tie = None
        game.clear_bit("OTIMB", "NDESCBIT")
        game.clear_bit("COFFI", "NDESCBIT")
        if verb == "TIE":
            game.tell("There is nothing it can be tied to.")
            return True
        return False
    if verb == "CLDN" and here == "CPANT":
        if tied_to is not None:
            game.tell(
                f"The {game.name(tied_to)} was not well braced and falls through the\n"
                "hole after you, nearly cracking your skull."
            )
            game.remove(tied_to)
            game.insert(tied_to, room_holder("CP"))
            if cmd.prso is not None:
                game.remove(cmd.prso)
                game.insert(cmd.prso, room_holder("CP"))
        else:
            game.tell("It's not really tied, but....")
        return False
    if verb == "TIE":
        if prsi == "RAILI":
            if game.flag("DOME-FLAG"):
                game.tell("The rope is already attached.")
            else:
                game.tell("The rope drops over the side and comes within ten feet of the floor.")
                game.set_flag("DOME-FLAG", True)
                rope_away(game, "DOME")
            return True
        if prsi in ("OTIMB", "COFFI"):
            if tied_to is not None:
                game.tell("The rope is already attached.")
            elif game.in_room(prsi):
                game.tell(f"The rope is fastened to a {game.name(prsi)}.")
                rope_away(game, here)
                state.timber_tie = prsi
                if prsi == "COFFI":
                    state.odesc1["COFFI"] = _string(game, "COFFIN-TIED")
                else:
                    state.odesc1["OTIMB"] = _string(game, "TIMBER-TIED")
                if here == "SLIDE":
                    game.tell("The rope dangles down the slide.")
                    game.set_bit(prsi, "NDESCBIT")
                elif here == "CPANT":
                    game.tell("The rope dangles down into the darkness.")
            else:
                game.tell("It is too clumsy when you are carrying it.")
            return True
        return False
    if verb == "UNTIE":
        if tied_to is not None or game.flag("DOME-FLAG"):
            if tied_to is not None:
                game.clear_bit(tied_to, "NDESCBIT")
                if tied_to == "COFFI":
                    state.odesc1["COFFI"] = _string(game, "COFFIN-UNTIED")
                else:
                    state.odesc1["OTIMB"] = _string(game, "TIMBER-UNTIED")
            game.set_flag("DOME-FLAG", False)
            state.timber_tie = None
            game.clear_bit("ROPE", "CLIMBBIT")
            game.clear_bit("ROPE", "NDESCBIT")
            game.tell("The rope is now untied.")
        else:
            game.tell("It is not tied to anything.")
        return True
    if verb == "DROP" and here == "DOME" and not game.flag("DOME-FLAG"):
        game.remove("ROPE")
        game.insert("ROPE", room_holder("MTORC"))
        game.tell("The rope drops gently to the floor below.")
        return True
    if verb == "TAKE":
        if game.flag("DOME-FLAG"):
            game.tell("The rope is tied to the railing.")
            return True
        if tied_to is not None:
            game.tell(f"The rope is tied to a {game.name(tied_to)}.")
            return True
    return False


@object_action("TIMBERS")
def timbers(game: Game, cmd: Command) -> bool:
    """TIMBERS: taking what the rope is tied to unties it."""
    if cmd.verb == "TAKE" and cmd.prso is not None and cmd.prso == game.state.timber_tie:
        game.tell(f"The rope comes loose as you take the {game.name(cmd.prso)}.")
        game.perform_verb("UNTIE", "ROPE")
    return False


@object_action("SLIDE-ROPE")
def slide_rope(game: Game, cmd: Command) -> bool:
    """SLIDE-ROPE: the piece of rope that hangs down the slide."""
    if cmd.verb == "TAKE":
        game.tell("What do you think is suspending you in midair?")
    elif cmd.verb == "DROP":
        game.tell("You tumble down the chute to the cellar.")
        go_and_look(game, "CELLA")
    elif cmd.verb in ("CLDN", "CLUP", "CLUDG"):
        return False
    else:
        game.tell("It's not easy to play with the rope in your position.")
    return True


@verb("UTFRM")
def untie_from(game: Game, cmd: Command) -> bool:
    """UNTIE-FROM: only what is tied can be untied from what it is tied to."""
    state = game.state
    if (
        cmd.prso == "ROPE"
        and ((game.flag("DOME-FLAG") and cmd.prsi == "RAILI") or cmd.prsi == state.timber_tie)
    ) or (cmd.prso == "BROPE" and state.btie is not None):
        assert cmd.prso is not None
        return game.perform_verb("UNTIE", cmd.prso)
    else:
        game.tell("It's not attached to that!")
    return True


@room_action("TORCH-ROOM")
def torch_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "TORCH-DESC"))
        if game.flag("DOME-FLAG"):
            game.tell(
                "A large piece of rope descends from the railing above, ending some\n"
                "five feet above your head."
            )
        return True
    return False


@room_action("DOME-ROOM")
def dome_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "DOME-DESC"))
        if game.flag("DOME-FLAG"):
            game.tell(
                "Hanging down from the railing is a rope which ends about ten feet\n"
                "from the floor below."
            )
        return True
    if verb == "JUMP":
        return jigs_up(game, "I'm afraid that the leap you attempted has done you in.")
    return False


@room_action("NO-OBJS")
def no_objs(game: Game, verb: str) -> bool:
    """NO-OBJS: the timber room and the shaft: they note whether you came empty-handed, and the
    bottom of the shaft pays ten points once, for reaching it with a light."""
    game.set_flag("EMPTY-HANDED", not game.contents_of("PLAYER"))
    if game.state.location == "BSHAF" and game.lit():
        points = game.state.counters.get("LIGHT-SHAFT", 10)
        game.score_upd(points)
        game.state.counters["LIGHT-SHAFT"] = 0
    return False
