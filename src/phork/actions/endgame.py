"""Getting into the end game (act4.mud, rooms.mud): the herald that announces it at full score,
the wait in the closed crypt, the magic phrase that goes straight there, and what changes once
you are in. Importing this module registers them.
"""

from __future__ import annotations

from phork.engine.describe import room_info
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, verb
from phork.model import PLAYER


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def _clock_of(expression: object) -> str | None:
    """The clock event named in an object's OLINT expression."""
    if isinstance(expression, dict) and "ref" in expression:
        return str(expression["ref"])
    parts = expression.get("args", []) if isinstance(expression, dict) else expression
    if isinstance(parts, list):
        for part in parts:
            if (event := _clock_of(part)) is not None:
                return event
    return None


def enter_end_game(game: Game) -> None:
    """ENTER-END-GAME: you keep the lamp (off, with a fresh battery) and the sword, and nothing
    else; the end game begins at the top of the stairs."""
    state = game.state
    game.clock_disable("EGHER")
    game.set_bit("LAMP", "LIGHTBIT")
    game.clear_bit("LAMP", "ONBIT")
    state.light_counts["LAMP"] = 0
    state.clocks["LNTIN"].tick = 350
    state.clocks["LNTIN"].enabled = False
    state.sword_demon = True
    state.thief_active = False
    for object_id in game.contents_of(PLAYER):
        props = game.world.objects[object_id].props
        if "OLINT" in props and (event := _clock_of(props["OLINT"])) is not None:
            game.clock_disable(event)
    game.set_bit("LAMP", "TOUCHBIT")
    game.set_bit("SWORD", "TOUCHBIT")
    game.remove("LAMP")
    game.remove("SWORD")
    state.contents[PLAYER] = ["LAMP", "SWORD"]
    game.set_flag("END-GAME", True)
    game.score_room("CRYPT")
    game.goto("TSTRS")
    room_info(game, 3)


@object_action("END-GAME-HERALD")
def end_game_herald(game: Game, cmd: Command) -> bool:
    """END-GAME-HERALD (the clock EGHER): the wraith announces that you have made it."""
    game.set_flag("END-GAME", True)
    game.tell(_string(game, "END-HERALD-1"))
    return True


@object_action("START-END")
def start_end(game: Game, cmd: Command) -> bool:
    """START-END (the clock STRTE): three moves after the crypt is closed, if it is still dark
    in there, you are taken to the end game."""
    if game.state.location == "CRYPT":
        if game.lit():
            game.clock_int("STRTE", 3)
        else:
            game.tell(_string(game, "PASS-WORD-INST"))
            game.set_flag("INCANT-OK", True)
            enter_end_game(game)
    return True


def password(name: str, key: str) -> str:
    """PW: the five letters that go with `key` for someone called `name`."""
    cells = range(5)
    letters = [ord(name[i % len(name)]) - 64 for i in cells]
    keys = [ord(key[i % len(key)]) - 64 for i in cells]
    total = sum(letters) % 8 + 8 * (sum(keys) % 8)
    word = ""
    for letter, k in zip(letters, keys, strict=True):
        value = (letter ^ k ^ total) & 31
        total = (total + 1) % 32
        if value > 26:
            value %= 26
        word += chr((value or 1) + 64)
    return word


@verb("INCAN")
def incant(game: Game, cmd: Command) -> bool:
    """INCANT and INCANTATION: a phrase of two words, each the password of the other for your
    name, takes you to the end game. Said at the end game's start, a single word is answered
    with its partner. (The list of users who are told the partner at any time, WINNERS, is
    not in the source.)"""
    words = [word for word, _ in game.quoted[0]]
    name = game.user
    state = game.state
    if state.spell is not None or "MRANT" in state.seen_rooms:
        game.tell("Incantations are useless once you have gotten this far.")
    elif not words or not words[0]:
        game.tell("That incantation seems to have been a failure.")
    elif len(words) == 1:
        if game.flag("INCANT-OK") and game.flag("END-GAME"):
            game.tell(f'A hollow voice replies: "{words[0]} ', end="")
            game.tell(password(name, words[0]) + '".')
            state.spell = words[0]
        else:
            game.tell("That spell has no obvious effect.")
    elif words[0] == password(name, words[1]) or words[1] == password(name, words[0]):
        game.tell(
            "As the last syllable of your spell fades into silence, darkness\n"
            "envelops you, and the earth shakes briefly.  Then all is quiet."
        )
        state.spell = words[0]
        enter_end_game(game)
    else:
        game.tell("That spell doesn't appear to have done anything useful.")
    return True
