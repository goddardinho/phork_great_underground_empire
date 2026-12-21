"""Runs every tests/transcripts/*.txt against the real world.

Transcript format: the text before the first "> " line is what the game prints on start;
each "> command" line is followed by the exact expected output. Lines starting with "#"
are comments. Output is compared exactly, so the transcripts are the oracle for behaviour.

Lines starting with "#@" set the scene where a transcript starts in the middle of the game
(the way there needs a fight or luck): "#@ goto ROOM", "#@ give OBJECT", "#@ flag NAME",
"#@ unflag NAME", "#@ bit OBJECT BIT", "#@ score N", "#@ move OBJECT HOLDER" (a holder is R:ROOM,
O:OBJECT or PLAYER). They also hold
chance still: "#@ thief off" keeps the thief away, "#@ roll N" makes every dice roll N and
"#@ rolls A,B,C" gives the rolls one by one, "#@ user NAME" sets the player's name. They take
effect in order, between the commands around them.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import FixedRandom, ScriptedRandom, make_game

TRANSCRIPTS = sorted((Path(__file__).parent / "transcripts").glob("*.txt"))


def read_transcript(path: Path) -> tuple[str, list[tuple[str, str]]]:
    start: list[str] = []
    steps: list[tuple[str, list[str]]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#@ "):
            steps.append((line[1:], []))
            continue
        if line.startswith("#"):
            continue
        if line.startswith("> "):
            steps.append((line[2:], []))
        elif any(not command.startswith("@ ") for command, _ in steps):
            steps[-1][1].append(line)
        else:
            start.append(line)
    return "\n".join(start).strip("\n"), [(cmd, "\n".join(out).strip("\n")) for cmd, out in steps]


@pytest.mark.parametrize("path", TRANSCRIPTS, ids=lambda p: p.stem)
def test_transcript(path: Path) -> None:
    game = make_game()
    start, steps = read_transcript(path)
    first = 0
    while first < len(steps) and steps[first][0].startswith("@ "):
        scene(game, steps[first][0])
        first += 1
    assert game.begin() == start, "start of game"
    for command, expected in steps[first:]:
        if command.startswith("@ "):
            scene(game, command)
            continue
        # an output may start or end with a blank line (the gold card's text starts with one),
        # which a transcript cannot show
        assert game.execute(command).strip("\n") == expected, f"after '> {command}'"


def scene(game: Game, directive: str) -> None:
    _, action, *args = directive.split()
    if action == "goto":
        game.state.location = args[0]
    elif action == "give":
        game.remove(args[0])
        game.state.contents.setdefault(PLAYER, []).append(args[0])
    elif action == "move":
        game.remove(args[0])
        game.insert(args[0], args[1])
    elif action == "flag":
        game.set_flag(args[0], True)
    elif action == "unflag":
        game.set_flag(args[0], False)
    elif action == "thief" and args == ["off"]:
        game.state.thief_active = False
    elif action == "user":
        game.user = args[0]
    elif action == "bit":
        game.set_bit(args[0], args[1])
    elif action == "score":
        game.state.score = game.state.raw_score = int(args[0])
        game.score_bless()  # as a restored game does
    elif action == "roll":
        game.rng = FixedRandom(int(args[0]))
    elif action == "rolls":
        game.rng = ScriptedRandom([int(n) for n in args[0].split(",")])
    else:
        raise AssertionError(f"unknown scene directive {directive!r}")
