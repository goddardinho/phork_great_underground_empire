"""Runs every tests/transcripts/*.txt against the real world.

Transcript format: the text before the first "> " line is what the game prints on start;
each "> command" line is followed by the exact expected output. Lines starting with "#"
are comments. Output is compared exactly, so the transcripts are the oracle for behaviour.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.helpers import make_game

TRANSCRIPTS = sorted((Path(__file__).parent / "transcripts").glob("*.txt"))


def read_transcript(path: Path) -> tuple[str, list[tuple[str, str]]]:
    start: list[str] = []
    steps: list[tuple[str, list[str]]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        if line.startswith("> "):
            steps.append((line[2:], []))
        elif steps:
            steps[-1][1].append(line)
        else:
            start.append(line)
    return "\n".join(start).strip("\n"), [(cmd, "\n".join(out).strip("\n")) for cmd, out in steps]


@pytest.mark.parametrize("path", TRANSCRIPTS, ids=lambda p: p.stem)
def test_transcript(path: Path) -> None:
    game = make_game()
    start, steps = read_transcript(path)
    assert game.begin() == start, "start of game"
    for command, expected in steps:
        assert game.execute(command) == expected, f"after '> {command}'"
