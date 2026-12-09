"""Runs every tests/transcripts/*.txt against the world fixture of the same name."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.helpers import make_game

TRANSCRIPTS = sorted((Path(__file__).parent / "transcripts").glob("*.txt"))


def read_transcript(path: Path) -> list[tuple[str, str]]:
    steps: list[tuple[str, list[str]]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        if line.startswith("> "):
            steps.append((line[2:], []))
        elif steps:
            steps[-1][1].append(line)
    return [(cmd, "\n".join(out).rstrip()) for cmd, out in steps]


@pytest.mark.parametrize("path", TRANSCRIPTS, ids=lambda p: p.stem)
def test_transcript(path: Path) -> None:
    game = make_game(f"{path.stem}.json")
    for command, expected in read_transcript(path):
        assert game.execute(command).rstrip() == expected, f"after '> {command}'"
