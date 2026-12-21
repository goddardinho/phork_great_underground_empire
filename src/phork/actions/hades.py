"""The Land of the Living Dead: what a dead player can do (DEAD-FUNCTION, act3.mud) and the
entrance to Hades (LLD-ROOM, act1.mud).

The dead player's action routine sees every command before its verb does (see
Game.apply_player_action): a false return lets the command through.
"""

from __future__ import annotations

from phork.actions.thief import lift_from_player, lift_from_room
from phork.engine.death import jigs_up
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action
from phork.engine.reports import bugger
from phork.model import PLAYER, room_holder

TEMPLE_ALTAR = "TEMP2"
FOREST = "FORE1"

# verb -> what the dead are told; the source lists them in these groups
DEAD_MESSAGES: dict[str, str] = {
    **dict.fromkeys(
        ("ATTAC", "BLOW", "DESTR", "KILL", "POKE", "STRIK", "SWING", "TAUNT"),
        "All such attacks are vain in your condition.",
    ),
    **dict.fromkeys(
        (
            "OPEN",
            "CLOSE",
            "EAT",
            "DRINK",
            "INFLA",
            "DEFLA",
            "TURN",
            "BURN",
            "TIE",
            "UNTIE",
            "RUB",
        ),
        "Even such a simple action is beyond your capabilities.",
    ),
    "TRNON": "You need no light to guide you.",
    "SCORE": "How can you think of your score in your condition?",
    "TELL": "No one can hear you.",
    "TAKE": "Your hand passes through its object.",
    **dict.fromkeys(("DROP", "THROW", "INVEN"), "You have no possessions."),
    "DIAGN": "You are dead.",
}


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


@object_action("DEAD-FUNCTION")
def dead_function(game: Game, cmd: Command) -> bool:
    verb = cmd.verb
    if verb == "WALK":
        # DARK-ROOM is the timber room's south-west exit, which a ghost cannot squeeze through
        if game.state.location == "TIMBE" and cmd.direction == "SW":
            game.tell("You cannot enter in your condition.")
            return True
        return False
    if verb in ("QUIT", "RESTA"):
        return False
    if verb in DEAD_MESSAGES:
        game.tell(DEAD_MESSAGES[verb])
        return True
    if verb == "LOOK":
        empty = not game.contents_of(room_holder(game.state.location))
        game.tell(
            "The room looks strange and unearthly"
            + ("." if empty else " and objects appear indistinct.")
        )
        if not game.room_bit(game.state.location, "RLIGHTBIT"):
            game.tell("Although there is no light, the room seems dimly illuminated.")
        return False
    if verb in ("BUG", "FEATU"):
        bugger(game, verb == "FEATU")
        return True
    if verb == "PRAY":
        if game.state.location == TEMPLE_ALTAR:
            game.set_bit("LAMP", "OVISON")
            game.goto(FOREST)
            game.state.player_action = None
            game.set_flag("GWIM-DISABLE", False)
            game.set_flag("ALWAYS-LIT", False)
            game.set_flag("DEAD", False)
            game.tell(_string(game, "LIFE"))
        else:
            game.tell("Your prayers are not heard.")
        return True
    game.tell("You can't do even that.")
    return True


@room_action("LLD-ROOM")
def lld_room(game: Game, verb: str) -> bool:
    """LLD-ROOM: the Entrance to Hades, where the spirits keep you out until the bell, the book
    and the candles have been used in the right order: ring the bell (it turns red hot and the
    candles drop), light the candles before the spirits' tension breaks, then read the book."""
    state = game.state
    cmd = game.cmd
    prso = cmd.prso if cmd is not None else None
    barred = not game.flag("LLD-FLAG")
    carried = game.contents_of(PLAYER)
    here = state.location
    if verb == "LOOK":
        game.tell(_string(game, "HELLGATE"))
        if barred:
            game.tell(
                "The way through the gate is barred by evil spirits, who jeer at your\n"
                "attempts to pass."
            )
        return True
    if barred and verb == "RING" and prso == "BELL":
        game.set_flag("XB", True)
        game.remove("BELL")
        game.insert("HBELL", room_holder(here))
        state.last_it = "HBELL"
        game.tell(_string(game, "EXOR1"))
        if "CANDL" in carried:
            game.tell("In your confusion, the candles drop to the ground (and they are out).")
            game.remove("CANDL")
            game.insert("CANDL", room_holder(here))
            game.clear_bit("CANDL", "ONBIT")
        game.clock_int("XBIN", 6, enable=True)
        game.clock_int("XBHIN", 20, enable=True)
        return True
    if (
        game.flag("XB")
        and "CANDL" in carried
        and game.bit("CANDL", "ONBIT")
        and not game.flag("XC")
    ):
        game.set_flag("XC", True)
        game.tell(_string(game, "EXOR2"))
        game.clock_disable("XBIN")
        game.clock_int("XCIN", 3, enable=True)
        return True
    if game.flag("XC") and verb == "READ" and prso == "BOOK":
        game.tell(_string(game, "EXOR3"))
        game.remove("GHOST")
        game.set_flag("LLD-FLAG", True)
        game.clock_disable("XCIN")
        return True
    if verb == "EXORC":
        if barred:
            if all(item in carried for item in ("BELL", "BOOK", "CANDL")):
                game.tell("You must perform the ceremony.")
            else:
                game.tell("You are not equipped for an exorcism.")
            return True
        return jigs_up(game, _string(game, "XORCST2"))
    return False


@object_action("XB-CINT")
def bell_clock(game: Game, cmd: Command) -> bool:
    """XB-CINT: the ceremony was left unfinished: the wraiths are amused and the bell is spent."""
    if not game.flag("XC") and game.state.location == "LLD1":
        game.tell(_string(game, "EXOR4"))
    game.set_flag("XB", False)
    return True


@object_action("XC-CINT")
def candle_clock(game: Game, cmd: Command) -> bool:
    """XC-CINT: the candles' moment has passed too."""
    game.set_flag("XC", False)
    return bell_clock(game, cmd)


@object_action("XBH-CINT")
def hot_bell_clock(game: Game, cmd: Command) -> bool:
    """XBH-CINT: the bell cools down and lies in the entrance again."""
    game.remove("HBELL")
    game.insert("BELL", room_holder("LLD1"))
    if game.state.location == "LLD1":
        game.tell("The bell appears to have cooled down.")
    return True


@object_action("HBELL-FUNCTION")
def hot_bell(game: Game, cmd: Command) -> bool:
    """HBELL-FUNCTION: the red hot bell can only be cooled with water."""
    verb = cmd.verb
    if verb == "TAKE":
        game.tell("The bell is very hot and cannot be taken.")
    elif verb == "RING" and cmd.prsi is not None:
        if game.bit(cmd.prsi, "BURNBIT"):
            game.tell(f"The {game.name(cmd.prsi)} burns and is consumed.")
            game.remove(cmd.prsi)
        elif cmd.prsi == "HANDS":
            game.tell("The bell is too hot to reach.")
        else:
            game.tell("The heat from the bell is too intense.")
    elif verb == "PORON":
        assert cmd.prso is not None
        game.remove(cmd.prso)
        game.tell("The water cools the bell and is evaporated.")
        game.clock_int("XBHIN", 0)
        hot_bell_clock(game, cmd)
    elif verb == "RING":
        game.tell("The bell is too hot to reach.")
    else:
        return False
    return True


@room_action("LLD2-ROOM")
def lld2_room(game: Game, verb: str) -> bool:
    if verb == "LOOK":
        text = _string(game, "LLD-DESC")
        if game.flag("ON-POLE"):
            text += _string(game, "LLD-DESC1")
        game.tell(text)
        return True
    return False


@object_action("GHOST-FUNCTION")
def ghost_function(game: Game, cmd: Command) -> bool:
    if cmd.prsi == "GHOST":
        game.tell("How can you attack a spirit with material objects?")
        return False
    if cmd.prso == "GHOST":
        game.tell("You seem unable to affect these spirits.")
        return True
    return False


@object_action("BODY-FUNCTION")
def body_function(game: Game, cmd: Command) -> bool:
    """BODY-FUNCTION: the bodies are not to be touched or burned."""
    if cmd.verb == "TAKE":
        game.tell("A force keeps you from taking the bodies.")
        return True
    if cmd.verb in ("MUNG", "BURN"):
        if not game.flag("ON-POLE"):
            game.set_flag("ON-POLE", True)
            game.insert("HPOLE", room_holder("LLD2"))
        return jigs_up(
            game,
            "The voice of the guardian of the dungeon booms out from the darkness \n"
            "'Your disrespect costs you your life!' and places your head on a pole.",
        )
    return False


@object_action("BLACK-BOOK")
def black_book(game: Game, cmd: Command) -> bool:
    if cmd.verb == "OPEN":
        game.tell("The book is already open to page 569.")
    elif cmd.verb == "CLOSE":
        game.tell("As hard as you try, the book cannot be closed.")
    elif cmd.verb == "BURN":
        assert cmd.prso is not None
        game.remove(cmd.prso)
        return jigs_up(
            game,
            "A booming voice says 'Wrong, cretin!' and you notice that you have\n"
            "turned into a pile of dust.",
        )
    else:
        return False
    return True


@object_action("SKELETON")
def skeleton(game: Game, cmd: Command) -> bool:
    """SKELETON: touch it and a ghost curses you, sending every valuable you carry or that
    lies here to the Land of the Living Dead."""
    game.tell(_string(game, "CURSESTR"))
    room = game.state.location
    from_room = lift_from_room(game, room, 100)  # the source robs the room first
    lost = lift_from_player(game) + from_room
    if lost:
        game.state.contents["R:LLD2"] = lost + game.contents_of("R:LLD2")
    return True
