"""The troll and the sword (act1.mud): the troll answers the fight demon and the player's
attempts to give it things, and the sword glows near villains. Importing this module registers
them. The thief's and the cyclops' routines are not ported."""

from __future__ import annotations

from phork.actions.mirror import eg_infested
from phork.engine import melee as _melee  # noqa: F401  (the fight demon runs before the sword's)
from phork.engine.death import jigs_up
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import daemon, object_action, room_action
from phork.model import PLAYER, object_holder, room_holder


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def snarf_object(game: Game, who: str, what: str) -> None:
    """SNARF-OBJECT: `who` picks up `what` from the room or from wherever it lies."""
    holder = game.holder_of(what)
    if holder is not None and holder != object_holder(who):
        game.remove(what)
        game.insert(what, object_holder(who))


@object_action("AXE-FUNCTION")
def axe_function(game: Game, cmd: Command) -> bool:
    if cmd.verb == "TAKE":
        game.tell("The troll's axe seems white-hot.  You can't hold on to it.")
        return True
    return False


@object_action("TROLL")
def troll(game: Game, cmd: Command) -> bool:
    state = game.state
    here = room_holder(state.location)
    verb = cmd.verb
    if verb == "FGHT?":
        if game.holder_of("AXE") == object_holder("TROLL"):
            return False
        if "AXE" in game.contents_of(here) and game.prob(75, 90):
            snarf_object(game, "TROLL", "AXE")
            if game.holder_of("TROLL") == here:
                game.tell("The troll, now worried about this encounter, recovers his bloody\naxe.")
            return True
        if game.holder_of("TROLL") == here:
            game.tell(
                "The troll, disarmed, cowers in terror, pleading for his life in\n"
                "the guttural tongue of the trolls."
            )
            return True
        return False
    if verb == "DEAD!":
        game.set_flag("TROLL-FLAG", True)
        return True
    if verb == "OUT!":
        game.clear_bit("AXE", "OVISON")
        state.odesc1["TROLL"] = _string(game, "TROLLOUT")
        game.set_flag("TROLL-FLAG", True)
        return True
    if verb == "IN!":
        game.set_bit("AXE", "OVISON")
        if game.holder_of("TROLL") == here:
            game.tell("The troll stirs, quickly resuming a fighting stance.")
        state.odesc1["TROLL"] = _string(game, "TROLLDESC")
        game.set_flag("TROLL-FLAG", False)
        return True
    if verb == "1ST?":
        return game.prob(33, 66)
    if (verb in ("THROW", "GIVE") and cmd.prso is not None) or verb in ("TAKE", "MOVE", "MUNG"):
        if state.ostrength["TROLL"] < 0:
            state.ostrength["TROLL"] = -state.ostrength["TROLL"]
            game.perform("TROLL", "IN!")
        if verb in ("THROW", "GIVE"):
            assert cmd.prso is not None
            if verb == "THROW":
                game.tell(
                    f"The troll, who is remarkably coordinated, catches the {game.name(cmd.prso)}"
                )
            else:
                game.tell("The troll, who is not overly proud, graciously accepts the gift")
            if cmd.prso == "KNIFE":
                game.tell(
                    "and being for the moment sated, throws it back.  Fortunately, the\n"
                    "troll has poor control, and the knife falls to the floor.  He does\n"
                    "not look pleased."
                )
                game.set_bit("TROLL", "FIGHTBIT")
            else:
                game.tell("and not having the most discriminating tastes, gleefully eats it.")
                game.remove(cmd.prso)
        elif verb in ("TAKE", "MOVE"):
            game.tell('The troll spits in your face, saying "Better luck next time."')
        else:
            game.tell("The troll laughs at your puny gesture.")
        return True
    if game.flag("TROLL-FLAG") and verb == "HELLO":
        game.tell("Unfortunately, the troll can't hear you.")
        return True
    return False


def infested(game: Game, room: str) -> bool:
    """INFESTED?: is a villain in the room, or the thief's demon (even where he cannot be seen)?"""
    if game.flag("END-GAME") and eg_infested(game, room):
        return True
    if room == game.state.thief_room and game.state.thief_active:
        return True
    return any(game.holder_of(v) == room_holder(room) for v in game.world.melee.villains)


@object_action("SWORD")
def sword(game: Game, cmd: Command) -> bool:
    """SWORD: once taken, the sword's demon watches for villains."""
    if cmd.verb == "TAKE":
        game.state.sword_demon = True
    return False


@daemon
def sword_glow(game: Game) -> bool:
    """SWORD-GLOW: the sword glows faintly with a villain in the next room and brightly with
    one in this room. It stops watching when it is not carried."""
    state = game.state
    if not state.sword_demon:
        return False
    if game.holder_of("SWORD") != PLAYER:
        state.sword_demon = False
        return False
    if infested(game, state.location):
        glow = 2
    elif any(
        exit_.to is not None and exit_.kind != "blocked" and infested(game, exit_.to)
        for exit_ in game.room.exits.values()
    ):
        glow = 1
    else:
        glow = 0
    before = game.otval("SWORD")
    if glow != before:
        game.tell(
            {
                2: "Your sword has begun to glow very brightly.",
                1: "Your sword is glowing with a faint blue glow.",
                0: "Your sword is no longer glowing.",
            }[glow]
        )
    state.otval["SWORD"] = glow
    return True


# ---- the cyclops ------------------------------------------------------------------------


def wrath_step(game: Game, wrath: int) -> int:
    """AOS-SOS: the cyclops grows more agitated, in whichever direction he was going."""
    wrath = wrath - 1 if wrath < 0 else wrath + 1
    if not game.flag("CYCLOPS-FLAG"):
        game.tell(game.world.strings["CYCLOMAD"][abs(wrath) - 1])
    return wrath


@object_action("CYCLOPS")
def cyclops(game: Game, cmd: Command) -> bool:
    """CYCLOPS: he sleeps, or wakes angry, or is fed the hot peppers and then the drink. The
    clock event CYCIN counts how long he has been left agitated."""
    state = game.state
    wrath = state.counters.get("CYCLOWRATH", 0)
    verb = cmd.verb
    if game.flag("CYCLOPS-FLAG"):
        if verb in ("WAKE", "KICK", "ATTAC", "BURN", "DESTR"):
            game.tell("The cyclops yawns and stares at the thing that woke him up.")
            game.set_flag("CYCLOPS-FLAG", False)
            game.clear_bit("CYCLO", "SLEEPBIT")
            game.set_bit("CYCLO", "FIGHTBIT")
            state.counters["CYCLOWRATH"] = abs(wrath)
            return True
        return False
    if verb == "GIVE":
        if cmd.prso == "FOOD":
            if wrath >= 0:
                game.remove("FOOD")
                game.tell(_string(game, "CYCLOFOOD"))
                state.counters["CYCLOWRATH"] = min(-1, -wrath)
            game.clock_int("CYCIN", -1)
        elif cmd.prso == "WATER":
            if wrath < 0:
                game.remove("WATER")
                game.set_bit("CYCLO", "SLEEPBIT")
                game.clear_bit("CYCLO", "FIGHTBIT")
                game.tell(
                    "The cyclops looks tired and quickly falls fast asleep (what did you\n"
                    "put in that drink, anyway?)."
                )
                game.set_flag("CYCLOPS-FLAG", True)
            else:
                game.tell("The cyclops apparently is not thirsty and refuses your generosity.")
                return False
        elif cmd.prso == "GARLI":
            game.tell("The cyclops may be hungry, but there is a limit.")
        else:
            game.tell("The cyclops is not so stupid as to eat THAT!")
        return True
    if verb in ("KILL", "THROW", "ATTAC", "DESTR", "POKE"):
        game.clock_int("CYCIN", -1)
        if verb == "POKE":
            game.tell("'Do you think I'm as stupid as my father was?', he says, dodging.")
        else:
            game.tell("The cyclops ignores all injury to his body with a shrug.")
        return True
    if verb == "TAKE":
        game.tell("The cyclops doesn't take kindly to being grabbed.")
        return True
    if verb == "TIE":
        game.tell("You cannot tie the cyclops, though he is fit to be tied.")
        return True
    if verb == "C-INT":
        if state.location == "CYCLO":
            if abs(wrath) > 5:
                game.clock_disable("CYCIN")
                return jigs_up(game, _string(game, "CYCLOKILL"))
            state.counters["CYCLOWRATH"] = wrath_step(game, wrath)
        else:
            game.clock_disable("CYCIN")
        return True
    return False


@room_action("CYCLOPS-ROOM")
def cyclops_room(game: Game, verb: str) -> bool:
    wrath = game.state.counters.get("CYCLOWRATH", 0)
    if verb == "LOOK":
        game.tell("This room has an exit on the west side, and a staircase leading up.")
        if game.flag("MAGIC-FLAG"):
            game.tell("The north wall, previously solid, now has a cyclops-sized hole in it.")
        elif game.flag("CYCLOPS-FLAG") and game.bit("CYCLO", "SLEEPBIT"):
            game.tell("The cyclops is sleeping blissfully at the foot of the stairs.")
        elif wrath == 0:
            game.tell(_string(game, "CYCLOLOOK"))
        elif wrath > 0:
            game.tell(_string(game, "CYCLOEYE"))
        else:
            game.tell(
                "The cyclops, having eaten the hot peppers, appears to be gasping.\n"
                "His enflamed tongue protrudes from his man-sized mouth."
            )
        return True
    if verb == "GO-IN" and wrath != 0:
        game.clock_enable("CYCIN")
    return False
