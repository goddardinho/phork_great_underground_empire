"""Death and the score: JIGS-UP, SCORE and FINISH (rooms.mud).

The first two deaths send the player to the Land of the Living Dead (see actions/hades.py for
what a ghost can do) and scatter what was carried; the third ends the game.
"""

from __future__ import annotations

from phork.engine.actors import GRAVE
from phork.engine.describe import PLAYER_OBJECT
from phork.engine.game import Game
from phork.engine.registry import MissingAction
from phork.model import PLAYER, room_holder

DEATH_PENALTY = -10
AFTERLIFE = "LLD1"
EGYPT = "EGYPT"

# <SETG RANDOM-LIST ...> in dung.mud: where the first things a dead player carried end up
RANDOM_LIST = ("LROOM", "KITCH", "CLEAR", "FORE3", "FORE2", "SHOUS", "FORE2", "KITCH", "EHOUS")
NO_SCATTER = frozenset({"RENDGAME", "RAIRBIT", "RWATERBIT"})

# SCORE's ranks: the fraction of the maximum score that earns each, best first
RANKS = (
    (0.95, "Wizard"),
    (0.9, "Master"),
    (0.8, "Winner"),
    (0.6, "Hacker"),
    (0.4, "Adventurer"),
    (0.2, "Junior Adventurer"),
    (0.1, "Novice Adventurer"),
    (0.05, "Amateur Adventurer"),
)


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def rank(fraction: float) -> str:
    if fraction == 1:
        return "Cheater"
    for threshold, title in RANKS:
        if fraction > threshold:
            return title
    return "Beginner" if fraction >= 0 else "Incompetent"


def score(game: Game, ask: bool = True) -> int:
    """SCORE: `ask` is true for the verb, which says the score "would be"; FINISH says "is"."""
    points = game.state.score
    moves = game.state.moves
    game.tell("")
    game.tell(
        f"Your score {'would be' if ask else 'is'} {points} [total of {game.score_max} points], "
        f"in {moves} {'move' if moves == 1 else 'moves'}."
    )
    game.tell("This score gives you the rank of ", end="")
    game.tell(rank(points / game.score_max) + ".")
    return points


def score_bless(game: Game) -> None:
    """SCORE-BLESS: at full score (or within ten points of it after one death) the end game
    begins, announced by a clock event that is not ingested yet."""
    top = game.score_max
    if game.state.score >= top or (game.state.deaths == 1 and game.state.score >= top - 10):
        raise MissingAction("SCORE-BLESS: end game herald (EGHER)")


def finish(game: Game) -> None:
    """FINISH without asking: show the score and leave the game."""
    score(game, ask=False)
    game.finished = True


def jigs_up(game: Game, desc: str, player: bool = False) -> bool:
    """JIGS-UP: the player dies, or the actor being told what to do (unless `player`). The
    source also handles the end game, which does not exist yet."""
    state = game.state
    if game.winner is not None and not player:
        game.tell(desc)
        game.tell(f"The {game.name(game.winner)} has died.")
        game.remove(game.winner)
        state.location = GRAVE
        return True
    game.tell(desc)
    game.score_upd(DEATH_PENALTY)
    state.vehicle = None
    game.remove(PLAYER_OBJECT)
    if state.deaths >= 2:
        game.tell(_string(game, "SUICIDAL"))
        finish(game)
        return True

    state.deaths += 1
    game.tell("")
    game.tell(_string(game, "DEATH"))
    game.set_flag("DEAD", True)
    game.set_flag("GWIM-DISABLE", True)
    game.set_flag("ALWAYS-LIT", True)
    state.player_action = "DEAD-FUNCTION"
    for object_id in game.contents_of(room_holder(state.location)):
        game.clear_bit(object_id, "FIGHTBIT")
    game.set_bit("ROBOT", "OVISON")

    inventory = state.contents.setdefault(PLAYER, [])
    lamp_holder = game.holder_of("LAMP")
    if lamp_holder is not None and lamp_holder.startswith("R:"):
        game.remove("LAMP")
        inventory.insert(0, "LAMP")
    elif any("LAMP" in ids for ids in state.cp_objs.values()):  # lying in a cell of the puzzle
        for ids in state.cp_objs.values():
            if "LAMP" in ids:
                ids.remove("LAMP")
        inventory.insert(0, "LAMP")
    elif "LAMP" in inventory:  # a lamp inside a carried container stays there
        inventory.insert(0, inventory.pop(inventory.index("LAMP")))

    game.clear_bit("DOOR", "TOUCHBIT")
    game.goto(AFTERLIFE)
    game.set_flag("EGYPT-FLAG", True)

    # ROB-ADV: treasures are taken from the player and scattered last
    treasures: list[str] = []
    for object_id in list(inventory):
        if game.otval(object_id) > 0 and not game.bit(object_id, "SACREDBIT"):
            inventory.remove(object_id)
            treasures.insert(0, object_id)
    if "COFFI" in inventory:
        inventory.remove("COFFI")
        game.insert("COFFI", room_holder(EGYPT))

    carried = list(inventory)
    inventory.clear()
    for object_id, room_id in zip(carried, RANDOM_LIST, strict=False):
        game.insert(object_id, room_holder(room_id))
    leftovers = treasures + carried[len(RANDOM_LIST) :]
    scatter = [r for r in game.world.room_order if not game.state.room_flags[r] & NO_SCATTER]
    for object_id, room_id in zip(leftovers, scatter, strict=False):
        game.insert(object_id, room_holder(room_id))

    # KILL-CINTS: clocks that die with the player stop
    for event in state.clock_order:
        if game.world.clocks[event].death:
            state.clocks[event].tick = 0
    return True
