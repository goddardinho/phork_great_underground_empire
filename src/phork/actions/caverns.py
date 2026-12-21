"""The glacier, the mirror room, the echo room, the windy cave and the odds and ends found
around them (act1.mud, act4.mud). Importing this module registers them."""

from __future__ import annotations

from phork.engine import registry
from phork.engine.death import jigs_up
from phork.engine.game import Game
from phork.engine.parser import Command, Parser, lex
from phork.engine.registry import object_action, room_action
from phork.engine.services import EndOfInput
from phork.model import PLAYER, room_holder


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def flaming(game: Game, object_id: str) -> bool:
    """FLAMING?: alight, giving light, and able to set things on fire."""
    return all(game.bit(object_id, bit) for bit in ("FLAMEBIT", "LIGHTBIT", "ONBIT"))


def torch_off(game: Game, torch: str) -> None:
    """TORCH-OFF: it burns out for good."""
    game.state.odesc2[torch] = "burned out ivory torch"
    game.state.odesc1[torch] = "There is a burned out ivory torch here."
    for bit in ("LIGHTBIT", "ONBIT", "FLAMEBIT"):
        game.clear_bit(torch, bit)


@object_action("GLACIER")
def glacier(game: Game, cmd: Command) -> bool:
    """GLACIER: only a thrown torch gets through, and melting it with a flame drowns you."""
    if cmd.verb == "THROW":
        if cmd.prso == "TORCH":
            game.tell(_string(game, "GLACIER-WIN"))
            game.remove("ICE")
            game.remove("TORCH")
            game.insert("TORCH", room_holder("STREA"))
            torch_off(game, "TORCH")
            if not game.lit():
                game.tell(
                    "The melting glacier seems to have carried the torch away, leaving\n"
                    "you in the dark."
                )
            game.set_flag("GLACIER-FLAG", True)
            return True
        game.tell("The glacier is unmoved by your ridiculous attempt.")
        return False
    if cmd.verb == "MELT" and cmd.prso == "ICE":
        assert cmd.prsi is not None
        if flaming(game, cmd.prsi):
            game.set_flag("GLACIER-MELT", True)
            if cmd.prsi == "TORCH":  # the source compares with a variable it never set
                torch_off(game, "TORCH")
            return jigs_up(
                game, "Part of the glacier melts, drowning you under a torrent of water."
            )
        game.tell(f"You certainly won't melt it with a {game.name(cmd.prsi)}.")
        return True
    return False


@room_action("GLACIER-ROOM")
def glacier_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "GLADESC"))
        if game.flag("GLACIER-FLAG"):
            game.tell("There is a large passageway leading westward.")
        elif game.flag("GLACIER-MELT"):
            game.tell("Part of the glacier has been melted.")
        return True
    return False


@object_action("TORCH-OBJECT")
def torch_object(game: Game, cmd: Command) -> bool:
    if cmd.verb == "TRNOF" and cmd.prso is not None and game.bit(cmd.prso, "ONBIT"):
        game.tell("You burn your hand as you attempt to extinguish the flame.")
        return True
    return False


@room_action("MIRROR-ROOM")
def mirror_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        game.tell(_string(game, "MIRR-DESC"))
        if game.flag("MIRROR-MUNG"):
            game.tell("Unfortunately, the mirror has been destroyed by your recklessness.")
        return True
    return False


@object_action("MIRROR-MIRROR")
def mirror_mirror(game: Game, cmd: Command) -> bool:
    """MIRROR-MIRROR: rubbing the mirror swaps this room with its twin, with everything on the
    floor. Breaking it brings seven years of bad luck."""
    broken = game.flag("MIRROR-MUNG")
    verb = cmd.verb
    if verb == "RUB" and not broken:
        here = game.state.location
        there = "MIRR2" if here == "MIRR1" else "MIRR1"
        contents = game.state.contents
        mine, theirs = f"R:{here}", f"R:{there}"
        contents[mine], contents[theirs] = contents.get(theirs, []), contents.get(mine, [])
        game.goto(there)
        game.tell("There is a rumble from deep within the earth and the room shakes.")
    elif verb in ("LKAT", "LKIN", "EXAMI"):
        if broken:
            game.tell("The mirror is broken into many pieces.")
        else:
            game.tell("There is an ugly person staring back at you.")
    elif verb == "TAKE":
        game.tell("Nobody but a greedy surgeon would allow you to attempt that trick.")
    elif verb in ("MUNG", "THROW", "POKE"):
        if broken:
            game.tell("Haven't you done enough already?")
        else:
            game.set_flag("MIRROR-MUNG", True)
            game.set_flag("LUCKY", False)
            game.tell(
                "You have broken the mirror.  I hope you have a seven years supply of\n"
                "good luck handy."
            )
    else:
        return False
    return True


@room_action("ECHO-ROOM")
def echo_room(game: Game, verb: str) -> bool:
    """ECHO-ROOM: until you say "echo" or walk out, the room takes over your input and says
    back what you type. It needs somebody to ask, so without a reader it does nothing."""
    reader = game.reader
    if game.flag("ECHO-FLAG") or game.flag("DEAD") or reader is None:
        return False
    prompt = game.flush()
    while True:
        try:
            line = reader(prompt)
        except EndOfInput:
            break
        game.state.moves += 1
        tokens, _ = lex(line)
        cmd = Command()
        parsed = bool(tokens) and Parser(game, quiet=True).eparse(tokens, cmd)
        if parsed and cmd.verb == "WALK" and cmd.direction in game.room.exits:
            game.cmd = cmd
            registry.VERBS["WALK"](game, cmd)
            break
        if cmd.verb == "BUG":
            game.tell("Feature", end="")
        elif cmd.verb == "FEATU":
            game.tell("That's right.", end="")
        else:
            game.tell(line)
            if line.upper().startswith("ECHO"):
                game.tell("The acoustics of the room change subtly.")
                game.clear_bit("BAR", "SACREDBIT")
                game.set_flag("ECHO-FLAG", True)
                break
        prompt = game.flush()
    return False


@room_action("CAVE2-ROOM")
def cave2_room(game: Game, verb: str) -> bool:
    """CAVE2-ROOM: the wind may blow your candles out as you enter."""
    if (
        verb == "GO-IN"
        and "CANDL" in game.contents_of(PLAYER)
        and game.prob(50, 80)
        and game.bit("CANDL", "ONBIT")
    ):
        game.clock_disable("CNDIN")
        game.clear_bit("CANDL", "ONBIT")
        game.tell("The cave is very windy at the moment and your candles have blown out.")
        if not game.lit():
            game.tell("It is now completely dark.")
    return False


@object_action("GRANITE")
def granite(game: Game, cmd: Command) -> bool:
    if cmd.verb == "FIND":
        if game.state.location in ("TEMP1", "TREAS"):
            game.tell("The north wall is solid granite here.")
        else:
            game.tell("There is no granite wall here.")
    else:
        game.tell("I see no granite wall here.")
    return True


@object_action("WALL-FUNCTION")
def wall_function(game: Game, cmd: Command) -> bool:
    """WALL-FUNCTION: where there are no walls there is no wall to see. (The end game's walls of
    the mirror box are not ported.)"""
    if game.flag("END-GAME"):
        raise registry.MissingAction("the walls of the end game's mirror box (WALL-FUNCTION)")
    if game.room_bit(game.state.location, "RNWALLBIT"):
        game.tell("I can't see any wall here.")
        return True
    return False


@object_action("RUSTY-KNIFE")
def rusty_knife(game: Game, cmd: Command) -> bool:
    """RUSTY-KNIFE: it pulses the sword when taken, and turns on whoever fights with it."""
    if cmd.verb == "TAKE":
        if "SWORD" in game.contents_of(PLAYER):
            game.tell(
                "As you pick up the rusty knife, your sword gives a single pulse\n"
                "of blinding blue light."
            )
        return False
    if (cmd.prsi == "RKNIF" and cmd.verb in ("ATTAC", "KILL")) or (
        cmd.verb in ("SWING", "THROW") and cmd.prso == "RKNIF" and cmd.prsi is not None
    ):
        game.remove("RKNIF")
        return jigs_up(game, _string(game, "RUSTY-KNIFE-STR"))
    return False


@object_action("PAINTING")
def painting(game: Game, cmd: Command) -> bool:
    if cmd.verb == "MUNG" and cmd.prso is not None:
        game.state.otval[cmd.prso] = 0
        game.state.odesc2[cmd.prso] = "worthless piece of canvas"
        game.state.odesc1[cmd.prso] = "There is a worthless piece of canvas here."
        game.tell(
            "Congratulations!  Unlike the other vandals, who merely stole the\n"
            "artist's masterpieces, you have destroyed one."
        )
        return True
    return False
