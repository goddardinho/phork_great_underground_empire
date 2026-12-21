"""Runs every tests/transcripts/*.txt against the real world.

Transcript format: the text before the first "> " line is what the game prints on start;
each "> command" line is followed by the exact expected output. Lines starting with "#"
are comments. Output is compared exactly, so the transcripts are the oracle for behaviour.

Lines starting with "#@" set the scene where a transcript starts in the middle of the game
(the way there needs a fight or luck): "#@ goto ROOM", "#@ give OBJECT", "#@ flag NAME". They
take effect in order, between the commands around them.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import make_game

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
        # a description may end in a blank line, which a transcript cannot show
        assert game.execute(command).rstrip("\n") == expected, f"after '> {command}'"


def scene(game: Game, directive: str) -> None:
    _, action, name = directive.split()
    if action == "goto":
        game.state.location = name
    elif action == "give":
        game.remove(name)
        game.state.contents.setdefault(PLAYER, []).append(name)
    elif action == "flag":
        game.set_flag(name, True)
    else:
        raise AssertionError(f"unknown scene directive {directive!r}")
