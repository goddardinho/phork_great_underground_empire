"""Containers and what they hold: the bottle, the water, and the grating (act1.mud)."""

from __future__ import annotations

from phork.actions.house import open_close
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action
from phork.engine.verbs import take_routine
from phork.model import PLAYER, object_holder

BOTTLE = "BOTTL"
WATER = "WATER"
GLOBAL_WATER = "GWATE"


@object_action("BOTTLE-FUNCTION")
def bottle_function(game: Game, cmd: Command) -> bool:
    """BOTTLE-FUNCTION: it shatters when thrown or destroyed, and shaking it open spills it."""
    if cmd.verb == "THROW":
        game.tell("The bottle hits the far wall and shatters.")
        if cmd.prso is not None:
            game.remove(cmd.prso)
        return True
    if cmd.verb == "MUNG":
        if cmd.prso is not None:
            game.remove(cmd.prso)
        game.tell("A brilliant maneuver destroys the bottle.")
        return True
    if (
        cmd.verb == "SHAKE"
        and game.bit(BOTTLE, "OPENBIT")
        and game.holder_of(WATER) == object_holder(BOTTLE)
    ):
        game.tell("The water spills to the floor and evaporates.")
        game.remove(WATER)
        return True
    return False


@object_action("WATER-FUNCTION")
def water_function(game: Game, cmd: Command) -> bool:
    """WATER-FUNCTION: water is both an object and, where there is a lot of it, a global one.
    Like the source it rewrites the command as it goes: filling something is putting water in it.
    """
    state = game.state
    vehicle = state.vehicle
    if cmd.verb == "GTHRO":
        game.tell(game.pick_one("SWIMYUKS"))
        return True
    if cmd.verb == "FILL":
        water = cmd.prsi
        cmd.verb, cmd.prsi, cmd.prso = "PUT", cmd.prso, water
        water_is_indirect = False
    elif cmd.prso in (GLOBAL_WATER, WATER):
        water = cmd.prso
        water_is_indirect = False
    else:
        water = cmd.prsi
        water_is_indirect = True
    assert water is not None
    if water == GLOBAL_WATER:
        water = WATER
        if cmd.verb in ("TAKE", "PUT"):
            game.remove(water)
    if water_is_indirect:
        cmd.prsi = water
    else:
        cmd.prso = water

    if cmd.verb in ("TAKE", "PUT") and not water_is_indirect:
        if vehicle is not None and (
            vehicle == cmd.prsi or (cmd.prsi is None and game.holder_of(water) != f"O:{vehicle}")
        ):
            game.tell(f"There is now a puddle in the bottom of the {game.obj(vehicle).name}.")
            assert cmd.prso is not None
            game.remove(cmd.prso)  # (which leaves it in no container, so it is always put in)
            game.insert(cmd.prso, object_holder(vehicle))
        elif cmd.prsi is not None and cmd.prsi != BOTTLE:
            game.tell(
                f"The water leaks out of the {game.obj(cmd.prsi).name} and evaporates immediately."
            )
            game.remove(water)
        elif BOTTLE in game.contents_of(PLAYER):
            if not game.bit(BOTTLE, "OPENBIT"):
                game.tell("The bottle is closed.")
            elif not game.contents_of(object_holder(BOTTLE)):
                game.remove(WATER)
                game.insert(WATER, object_holder(BOTTLE))
                game.tell("The bottle is now full of water.")
        elif game.holder_of(cmd.prso or "") == object_holder(BOTTLE) and (
            cmd.verb == "TAKE" and cmd.prsi is None
        ):
            cmd.prso = BOTTLE
            take_routine(game, cmd)
            cmd.prso = water
        else:
            game.tell("The water slips through your fingers.")
    elif water_is_indirect:
        game.tell("Nice try.")
    elif cmd.verb in ("DROP", "POUR", "GIVE"):
        game.remove(WATER)
        if vehicle is not None:
            game.tell(f"There is now a puddle in the bottom of the {game.obj(vehicle).name}.")
            game.insert(WATER, object_holder(vehicle))
        else:
            game.tell("The water spills to the floor and evaporates immediately.")
    elif cmd.verb == "THROW":
        game.tell("The water splashes on the walls, and evaporates immediately.")
        game.remove(WATER)
    else:
        return False
    return True


@object_action("GRATE-FUNCTION")
def grate_function(game: Game, cmd: Command) -> bool:
    """GRATE-FUNCTION: the grating opens only once it is unlocked, and lets light into the
    Grating Room while it is open."""
    if cmd.verb not in ("OPEN", "CLOSE"):
        return False
    if not game.flag("GRUNLOCK"):
        game.tell("The grating is locked.")
        return True
    opened = (
        "The grating opens."
        if game.state.location == "CLEAR"
        else "The grating opens to reveal trees above you."
    )
    open_close(game, "GRATE", cmd, opened, "The grating is closed.")
    if game.bit("GRATE", "OPENBIT"):
        game.set_room_bit("MGRAT", "RLIGHTBIT")
    else:
        game.clear_room_bit("MGRAT", "RLIGHTBIT")
    return True
