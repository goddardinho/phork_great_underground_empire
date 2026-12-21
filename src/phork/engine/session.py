"""Leaving, restarting, saving, restoring and scripting (FINISH, RESTART, DO-SAVE, DO-RESTORE,
DO-SCRIPT and DO-UNSCRIPT in rooms.mud). Importing this module registers the verbs.

These are the verbs that reach outside the game: they ask a question (`Game.yes_no`) or use
files (`Game.store`). A save file is the JSON of `State` and nothing else; the source's own
format is a binary image of its variables and cannot be read here.
"""

from __future__ import annotations

import json

from phork.engine.death import score, score_bless
from phork.engine.describe import room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import verb
from phork.engine.services import SCRIPT_FILE, printable
from phork.model import State

SAVE_VERSION = 1  # SAVE-VERSION: a save file of another version is refused
END_GAME_ROOM = "TSTRS"  # once the player has been here, saves and restores are refused


def save_file(game: Game) -> str:
    return f"ZORK.{game.save_name}"


@verb("QUIT")
def quit_game(game: Game, cmd: Command) -> bool:
    """FINISH: show the score and ask. The source also records the game in a log (RECORD)."""
    score(game, ask=True)
    game.tell("Do you wish to leave the game? (Y is affirmative): ")
    if game.yes_no():
        game.finished = True
    else:
        game.tell("OK.")
    return True


@verb("RESTA")
def restart(game: Game, cmd: Command) -> bool:
    """RESTART: start the dungeon again. The source reloads its saved image and carries on from
    the start of the game; here that is a fresh state and the first room."""
    score(game, ask=True)
    game.tell("Do you wish to restart? (Y is affirmative): ")
    if game.yes_no():
        game.tell("Restarting.")
        game.restart()
        room_info(game)
    return True


def unscript(game: Game, verbose: bool = True) -> None:
    """DO-UNSCRIPT"""
    if game.scripting:
        game.scripting = False
        if verbose:
            game.tell("Scripting off.")
    elif verbose:
        game.tell("Scripting wasn't on.")


@verb("SCRIP")
def script(game: Game, cmd: Command) -> bool:
    """DO-SCRIPT: from now on every command and its reply are appended to ZORK.SCRIPT."""
    if game.scripting:
        game.tell("You are already scripting.")
    elif game.store.write(SCRIPT_FILE, ""):
        game.scripting = True
        game.tell(f"Scripting to <{game.user}>ZORK.SCRIPT")
    else:
        game.tell("I can't open the script channel.")
    return True


@verb("UNSCR")
def unscript_verb(game: Game, cmd: Command) -> bool:
    unscript(game)
    return True


@verb("SAVE")
def save(game: Game, cmd: Command) -> bool:
    """DO-SAVE: write the state (where the player is, what they carry, the score, the clocks:
    everything in `State`) to ZORK.SAVE, and carry on. The source calls FINISH after a save,
    which leaves the game; here the game goes on and says "Saved." instead."""
    if END_GAME_ROOM in game.state.seen_rooms:
        game.tell("Saves not permitted from end game.")
        return True
    if game.scripting:
        unscript(game)
    game.tell("Saving.")
    data = json.dumps({"version": SAVE_VERSION, "state": game.state.to_dict()})
    if game.store.write(save_file(game), data):
        game.tell("Saved.")
    else:
        game.tell("Save failed.")
    return True


@verb("RESTO")
def restore(game: Game, cmd: Command) -> bool:
    """DO-RESTORE: replace the state with the one in ZORK.SAVE."""
    if END_GAME_ROOM in game.state.seen_rooms:
        game.tell("Restores not permitted into end game.")
        return True
    text = game.store.read(save_file(game))
    if text is None:
        game.tell("Restore failed.")
        return True
    restored = _load(game, text)
    if restored is None:
        game.tell("Restore failed.")
    else:
        game.state = restored
        score_bless(game)
        game.tell("Restored.")
    room_info(game, 3)
    return True


def _clean(value: object) -> object:
    """The strings of a save file, with the control characters taken out (see `printable`)."""
    if isinstance(value, str):
        return printable(value)
    if isinstance(value, list):
        return [_clean(item) for item in value]
    if isinstance(value, dict):
        return {_clean(key): _clean(item) for key, item in value.items()}
    return value


def _load(game: Game, text: str) -> State | None:
    try:
        data = json.loads(text)
        if data["version"] != SAVE_VERSION:
            game.tell("ERROR--Save file is incompatible with this version of Dungeon.")
            return None
        return State.from_dict(_clean(data["state"]))  # type: ignore[arg-type]
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, RecursionError):
        return None
