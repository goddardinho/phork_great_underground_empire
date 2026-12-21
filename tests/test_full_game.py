"""The whole game, played from West of House to the Treasury of Zork: all 616 points, then the
end game's 100.

`walkthrough.txt` is one command per line. The `#=` lines check the state reached so far (score,
deaths, location, the end game's score, and that the game is over). Nothing is set or moved
behind the engine's back: this is the game as a player meets it, run on the default random
generator, so the troll, the thief, the round room and the other dice come out the same way every
time. If a change to the engine alters what asks for a random number, the walkthrough has to be
replayed and the fights and the wanderings adjusted.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path

from phork.engine.services import EndOfInput
from tests.helpers import make_game

WALKTHROUGH = Path(__file__).with_name("walkthrough.txt")


def test_the_whole_game_from_the_house_to_the_treasury() -> None:
    items = [
        line.strip()
        for line in WALKTHROUGH.read_text().splitlines()
        if line.strip() and not line.startswith("# ")
    ]
    queue = deque(items)

    def reader(text: str) -> str:
        # the Loud Room asks for what to echo; the next line is the answer
        if not queue or queue[0].startswith("#="):
            raise EndOfInput
        return queue.popleft()

    game = make_game()
    game.reader = reader
    game.begin()
    last = ""
    while queue:
        item = queue.popleft()
        if not item.startswith("#="):
            last = item
            game.execute(item)
            continue
        what, _, value = item[2:].strip().partition(" ")
        if what == "score":
            assert game.state.score == int(value), f"score after '{last}'"
        elif what == "deaths":
            assert game.state.deaths == int(value), f"deaths after '{last}'"
        elif what == "location":
            assert game.state.location == value, f"location after '{last}'"
        elif what == "endgame-score":
            assert game.state.eg_score == int(value)
        elif what == "finished":
            assert game.finished, f"game not over after '{last}'"
        else:
            raise AssertionError(f"unknown check {item}")
    assert not queue
