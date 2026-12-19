"""The Land of the Living Dead: what a dead player can do (DEAD-FUNCTION, act3.mud) and the
entrance to Hades (LLD-ROOM, act1.mud).

The dead player's action routine sees every command before its verb does (see
Game.apply_player_action): a false return lets the command through.
"""

from __future__ import annotations

from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action
from phork.engine.reports import bugger
from phork.model import room_holder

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
    """LLD-ROOM: only the description is ported. The bell, book and candles that lift the
    curse need the RING and EXORC verbs, which do not exist yet."""
    if verb != "LOOK":
        return False
    game.tell(_string(game, "HELLGATE"))
    if not game.flag("LLD-FLAG"):
        game.tell(
            "The way through the gate is barred by evil spirits, who jeer at your\n"
            "attempts to pass."
        )
    return True
