"""The gnomes: the volcano gnome who shows the way out for a treasure (act2.mud) and the Zurich
gnome of the bank (act3.mud). Importing this module registers them."""

from __future__ import annotations

from phork.actions.thief import bomb
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action
from phork.model import room_holder


@object_action("GNOME-FUNCTION")
def gnome_function(game: Game, cmd: Command) -> bool:
    """GNOME-FUNCTION: give him a treasure and he opens the door; hand him the bomb and he
    leaves; if you wait, he leaves. It is also the clock action GNOIN (verb C-INT)."""
    here = game.state.location
    if cmd.verb in ("GIVE", "THROW"):
        prso = cmd.prso
        assert prso is not None
        name = game.name(prso)
        if game.otval(prso) != 0:
            game.tell(
                f"Thank you very much for the {name}.  I don't believe \n"
                "I've ever seen one as beautiful. 'Follow me', he says, and a door \n"
                "appears on the west end of the ledge.  Through the door, you can see\n"
                "a narrow chimney sloping steeply downward.  The gnome moves quickly,\n"
                "and he disappears from sight."
            )
            game.remove(prso)
            game.remove("GNOME")
            game.set_flag("GNOME-DOOR", True)
        elif bomb(game, prso):
            # The source inserts the brick in the room even when you still hold it
            # (leaving it in both places); here it just ends up in the room.
            if game.holder_of("BRICK") != room_holder(here):
                game.remove("BRICK")
                game.insert("BRICK", room_holder(here))
            game.remove("GNOME")
            game.clock_disable("GNOIN")
            game.clock_disable("VLGIN")
            game.tell("'That certainly wasn't what I had in mind', he says, and disappears.")
        else:
            game.tell(
                "'That wasn't quite what I had in mind', he says, crunching the\n"
                f"{name} in his rock-hard hands."
            )
            game.remove(prso)
        return True
    if cmd.verb == "C-INT":
        if game.holder_of("GNOME") == room_holder(here):
            game.tell(
                "The gnome glances at his watch.  'Oops.  I'm late for an\n"
                "appointment!' He disappears, leaving you alone on the ledge."
            )
        game.remove("GNOME")
        return True
    game.tell("The gnome appears increasingly nervous.")
    if not game.flag("GNOME-FLAG"):
        game.clock_int("GNOIN", 5)
    game.set_flag("GNOME-FLAG", True)
    return True
