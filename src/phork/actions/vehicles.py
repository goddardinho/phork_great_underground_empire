"""The routines of the vehicles: the barrel, the boats and the bucket (act2.mud, act3.mud).

Each is one routine in the source that is called two ways: the ordinary way, as an object
action, and with an extra argument by RDCOM: READ-IN before the player's verb (true means the
routine dealt with it) and READ-OUT once the turn is over. `@vehicle_action` registers both.
"""

from __future__ import annotations

from phork.engine.death import jigs_up
from phork.engine.describe import PLAYER_OBJECT, room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action, vehicle_action
from phork.model import PLAYER, object_holder, room_holder


def _name(game: Game, object_id: str) -> str:
    return game.obj(object_id).name


def _on_ground(game: Game, object_id: str) -> bool:
    return object_id in game.contents_of(room_holder(game.state.location))


@vehicle_action("BARREL")
def barrel(game: Game, cmd: Command, phase: str | None) -> bool:
    """BARREL: from inside it, little can be done."""
    if phase != "IN":
        return False
    if cmd.verb == "WALK":
        game.tell("You cannot move the barrel.")
    elif cmd.verb == "LOOK":
        game.tell(
            "You are inside a barrel.  Congratulations.  Etched into the side of the\n"
            "barrel is the word 'Geronimo!'.  From your position, you cannot see \n"
            "the falls."
        )
    elif cmd.verb == "TAKE":
        game.tell(game.pick_one("YUKS"))
    elif cmd.verb == "BURN":
        game.tell("The barrel is damp and cannot be burned.")
    else:
        return False
    return True


@object_action("DBOAT-FUNCTION")
def dboat_function(game: Game, cmd: Command) -> bool:
    """DBOAT-FUNCTION: the punctured boat."""
    if cmd.verb == "INFLA":
        game.tell("This boat will not inflate since some moron put a hole in it.")
    elif cmd.verb == "PLUG":
        if cmd.prsi == "PUTTY":
            game.tell("Well done.  The boat is repaired.")
            holder = game.holder_of("DBOAT") or ""
            game.remove("DBOAT")
            if holder.startswith("R:"):
                game.insert("IBOAT", holder)
            else:  # carried: the mended boat takes its place in the hands
                game.take_object("IBOAT")
        else:
            assert cmd.prsi is not None
            game.tell(f"With a {_name(game, cmd.prsi)}?")
    else:
        return False
    return True


@vehicle_action("RBOAT-FUNCTION")
def rboat_function(game: Game, cmd: Command, phase: str | None) -> bool:
    """RBOAT-FUNCTION: the inflated boat."""
    if phase is not None:
        return False
    here = room_holder(game.state.location)
    if cmd.verb == "BOARD":
        if "STICK" not in game.contents_of(PLAYER):
            return False
        game.tell("There is a hissing sound and the boat deflates.")
        game.remove("RBOAT")
        game.insert("DBOAT", here)
    elif cmd.verb == "INFLA":
        game.tell("Inflating it further would probably burst it.")
    elif cmd.verb == "DEFLA":
        if game.state.vehicle == "RBOAT":
            game.tell("You can't deflate the boat while you're in it.")
        elif not _on_ground(game, "RBOAT"):
            game.tell("The boat must be on the ground to be deflated.")
        else:
            game.tell("The boat deflates.")
            game.set_flag("DEFLATE", True)
            game.remove("RBOAT")
            game.insert("IBOAT", here)
    else:
        return False
    return True


@object_action("IBOAT-FUNCTION")
def iboat_function(game: Game, cmd: Command) -> bool:
    """IBOAT-FUNCTION: the deflated boat."""
    if cmd.verb != "INFLA":
        return False
    if not _on_ground(game, "IBOAT"):
        game.tell("The boat must be on the ground to be inflated.")
    elif cmd.prsi == "PUMP":
        game.tell("The boat inflates and appears seaworthy.")
        game.set_flag("DEFLATE", False)
        game.remove("IBOAT")
        game.insert("RBOAT", room_holder(game.state.location))
    elif cmd.prsi == "LUNGS":
        game.tell("You don't have enough lung power to inflate it.")
    else:
        assert cmd.prsi is not None
        game.tell(f"With a {_name(game, cmd.prsi)}?  Surely you jest!")
    return True


def pass_the_bucket(game: Game, room: str, bucket: str) -> None:
    """PASS-THE-BUCKET: move the bucket, and the player with it if they are inside."""
    game.remove(bucket)
    game.insert(bucket, room_holder(room))
    if game.state.vehicle == bucket:
        game.goto(room)
        room_info(game)


@vehicle_action("BUCKET")
def bucket(game: Game, cmd: Command, phase: str | None) -> bool:
    """BUCKET: the bucket in the well rises when it is filled and sinks when it is emptied."""
    if phase == "IN":
        return False
    if cmd.verb == "C-INT":
        # the water leaks out; with none to lose the event is done
        if game.holder_of("WATER") == object_holder("BUCKE"):
            game.remove("WATER")
        else:
            return True
    if cmd.verb == "BURN" and cmd.prso == "BUCKE":
        game.tell("The bucket is fireproof, and won't burn.")
        return True
    if cmd.verb == "KICK":
        jigs_up(game, "If you insist.")
        return True
    if phase == "OUT":
        has_water = game.holder_of("WATER") == object_holder("BUCKE")
        if has_water and not game.flag("BUCKET-TOP"):
            game.tell("The bucket rises and comes to a stop.")
            game.set_flag("BUCKET-TOP", True)
            pass_the_bucket(game, "TWELL", "BUCKE")
            game.clock_int("BCKIN", 100)
        elif game.flag("BUCKET-TOP") and not has_water:
            game.tell("The bucket descends and comes to a stop.")
            game.set_flag("BUCKET-TOP", False)
            pass_the_bucket(game, "BWELL", "BUCKE")
    return False


# ---- the balloon ------------------------------------------------------------------------

BALLOON = "BALLO"
RECEPTACLE = "RECEP"
VOLCANO_BOTTOM = "VLBOT"


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def put_balloon(game: Game, there: str, text: str) -> None:
    """PUT-BALLOON: the balloon moves while the player is not in it."""
    here = game.state.location
    if "LEDG" in here or here == VOLCANO_BOTTOM:
        game.tell(f"You watch as the balloon slowly {text}")
    game.remove(BALLOON)
    game.state.bloc = there
    game.insert(BALLOON, room_holder(there))


def _fly_to(game: Game, room: str, text: str) -> None:
    """The player is in the balloon: it goes to `room` and the player sees the new place."""
    game.state.bloc = room
    game.goto(room)
    game.tell(text)
    room_info(game)


def rise_and_shine(game: Game) -> None:
    """RISE-AND-SHINE: the balloon goes up one level."""
    game.clock_int("BINT", 3)
    here = game.state.location
    inside = game.state.vehicle == BALLOON
    where = game.state.bloc
    if "VAIR" in where:
        level = where[where.index("VAIR") + 4 :]
        if level == "4":
            game.clock_disable("BRNIN")
            game.clock_disable("BINT")
            game.remove(BALLOON)
            game.insert("DBALL", room_holder(VOLCANO_BOTTOM))
            if inside:
                jigs_up(
                    game,
                    "Your balloon has hit the rim of the volcano, ripping the cloth and\n"
                    "causing you a 500 foot drop.  Did you get your flight insurance?",
                )
            elif here == VOLCANO_BOTTOM:
                game.tell(
                    "You watch the balloon explode after hitting the rim; its tattered\n"
                    "remains land on the ground by your feet."
                )
            else:
                game.tell("You hear a boom and notice that the balloon is falling to the ground.")
            game.state.bloc = VOLCANO_BOTTOM
        elif inside:
            _fly_to(game, f"VAIR{int(level) + 1}", "The balloon ascends.")
        else:
            put_balloon(game, f"VAIR{int(level) + 1}", "ascends.")
    elif "LEDG" in where:
        level = where[where.index("LEDG") + 4 :]
        if inside:
            _fly_to(game, f"VAIR{level}", "The balloon leaves the ledge.")
        else:
            game.clock_int("VLGIN", 10)
            put_balloon(
                game,
                f"VAIR{level}",
                "floats away.  It seems to be ascending,\ndue to its light load.",
            )
    elif inside:
        _fly_to(game, "VAIR1", "The balloon rises slowly from the ground.")
    else:
        put_balloon(game, "VAIR1", "lifts off.")


def decline_and_fall(game: Game) -> None:
    """DECLINE-AND-FALL: with no fire in the receptacle the balloon comes down a level."""
    game.clock_int("BINT", 3)
    inside = game.state.vehicle == BALLOON
    where = game.state.bloc
    if "VAIR" not in where:
        return
    level = where[where.index("VAIR") + 4 :]
    if level != "1":
        if inside:
            _fly_to(game, f"VAIR{int(level) - 1}", "The balloon descends.")
        else:
            put_balloon(game, f"VAIR{int(level) - 1}", "descends.")
    elif not inside:
        put_balloon(game, VOLCANO_BOTTOM, "lands.")
    else:
        game.state.bloc = VOLCANO_BOTTOM
        game.goto(VOLCANO_BOTTOM)
        if game.state.binf is not None:
            game.tell("The balloon has landed.")
            game.clock_int("BINT", 0)
            room_info(game)
        else:
            game.remove(BALLOON)
            game.insert("DBALL", room_holder(VOLCANO_BOTTOM))
            game.state.vehicle = None
            game.remove(PLAYER_OBJECT)  # the player's own object went with the balloon
            game.clock_int("BINT", 0)
            game.clock_disable("BINT")
            game.tell("You have landed, but the balloon did not survive.")


@vehicle_action("BALLOON")
def balloon(game: Game, cmd: Command, phase: str | None) -> bool:
    """BALLOON: it rises while something burns in its receptacle and sinks when nothing does."""
    state = game.state
    if phase == "OUT":
        if cmd.verb == "LOOK":
            if state.binf is not None:
                game.tell(
                    "The cloth bag is inflated and there is a "
                    f"{_name(game, state.binf)} burning in the receptacle."
                )
            else:
                game.tell("The cloth bag is draped over the the basket.")
            if state.btie is not None:
                game.tell("The balloon is tied to the hook.")
        return False
    if phase == "IN":
        if cmd.verb == "WALK":
            exit_ = game.room.exits.get(cmd.direction or "")
            if exit_ is None:
                game.tell("I'm afraid you can't control the balloon in this way.")
                return True
            if state.btie is not None:
                game.tell("You are tied to the ledge.")
                return True
            if exit_.kind == "room" and exit_.to and not game.room_bit(exit_.to, "RMUNGBIT"):
                state.bloc = exit_.to
            game.clock_int("BINT", 3)
        elif cmd.verb == "TAKE" and cmd.prso is not None and state.binf == cmd.prso:
            game.tell(f"You don't really want to hold a burning {_name(game, cmd.prso)}.")
            return True
        elif (
            cmd.verb == "PUT"
            and cmd.prsi == RECEPTACLE
            and game.contents_of(object_holder(RECEPTACLE))
        ):
            game.tell("The receptacle is already occupied.")
            return True
        return False
    if cmd.verb == "C-INT":
        if (game.bit(RECEPTACLE, "OPENBIT") and state.binf is not None) or (
            "LEDG" in state.location
        ):
            rise_and_shine(game)
        else:
            decline_and_fall(game)
    return False


def balloon_burn(game: Game, cmd: Command) -> None:
    """BALLOON-BURN: something set alight inside the receptacle heats the balloon."""
    prso = cmd.prso
    assert prso is not None
    game.tell(f"The {_name(game, prso)} burns inside the receptacle.")
    game.clock_int("BRNIN", game.int_prop(prso, "OSIZE") * 20)
    for flag in ("FLAMEBIT", "LIGHTBIT", "ONBIT"):
        game.set_bit(prso, flag)
    for flag in ("TAKEBIT", "READBIT"):
        game.clear_bit(prso, flag)
    if game.state.binf is None:
        game.tell("The cloth bag inflates as it fills with hot air.")
        if not game.flag("BLAB"):
            game.insert("BLABE", object_holder(BALLOON))
        game.set_flag("BLAB", True)
        game.state.binf = prso
        game.clock_int("BINT", 3)


@object_action("BURNUP")
def burnup(game: Game, cmd: Command) -> bool:
    """BURNUP: what was burning in the receptacle has burned out."""
    burning = game.contents_of(object_holder(RECEPTACLE))[0]
    if game.state.location == game.state.bloc:
        game.tell(
            f"You notice that the {_name(game, burning)} has burned out, and that\n"
            "the cloth bag starts to deflate."
        )
    game.remove(burning)
    game.state.binf = None
    return True


def basket_part(game: Game, cmd: Command) -> bool:
    """BCONTENTS: the receptacle, the bag and the wire are parts of the basket."""
    assert cmd.prso is not None
    name = _name(game, cmd.prso)
    if cmd.verb == "TAKE":
        # the flag 0 of the first TELL keeps the line open for the second
        game.tell(f"The {name} is an integral part of the basket and cannot\nbe removed.", end="")
        if cmd.prso == "BROPE":
            game.tell(" The wire might possibly be tied, though.")
        else:
            game.tell("")
    elif cmd.verb in ("FIND", "EXAMI"):
        game.tell(
            f"The {name} is part of the basket.  It may be manipulated\n"
            "within the basket but cannot be removed."
        )
    else:
        return False
    return True


object_action("BCONTENTS")(basket_part)


@object_action("WIRE-FUNCTION")
def wire_function(game: Game, cmd: Command) -> bool:
    """WIRE-FUNCTION: the wire ties the basket to a hook on a ledge."""
    state = game.state
    if cmd.verb in ("TAKE", "FIND", "EXAMI"):
        return basket_part(game, cmd)
    if cmd.verb == "TIE":
        if cmd.prso == "BROPE" and cmd.prsi in ("HOOK1", "HOOK2"):
            state.btie = cmd.prsi
            state.odesc1[cmd.prsi] = "The basket is anchored to a small hook by the braided wire."
            game.clock_disable("BINT")
            game.tell("The balloon is fastened to the hook.")
            return True
    elif cmd.verb == "UNTIE" and cmd.prso == "BROPE":
        if state.btie is not None:
            game.clock_int("BINT", 3, enable=True)
            state.odesc1[state.btie] = _string(game, "HOOK-DESC")
            state.btie = None
            game.tell("The wire falls off of the hook.")
        else:
            game.tell("The wire is not tied to anything.")
        return True
    return False


@object_action("VOLGNOME")
def volgnome(game: Game, cmd: Command) -> bool:
    """VOLGNOME: on a ledge, the volcano gnome appears."""
    if "LEDG" in game.state.location:
        game.tell(_string(game, "GNOME-DESC"))
        game.insert("GNOME", room_holder(game.state.location))
    else:
        game.clock_int("VLGIN", 1)
    return True


@room_action("LEDGE-FUNCTION")
def ledge_function(game: Game, verb: str) -> bool:
    """LEDGE-FUNCTION: the wide ledge, whose south door may be blocked."""
    if verb == "LOOK":
        game.tell(
            "You are on a wide ledge high into the volcano.  The rim of the\n"
            "volcano is about 200 feet above and there is a precipitous drop below\n"
            "to the bottom.",
            end="",
        )
        if game.room_bit("SAFE", "RMUNGBIT"):
            game.tell(" The way to the south is blocked by rubble.")
        else:
            game.tell(" There is a small door to the south.")
        return True
    return False
