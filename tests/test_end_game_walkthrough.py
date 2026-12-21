from __future__ import annotations

from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import make_game

ANSWERS = {
    0: "temple",
    1: "forest",
    2: "30003",
    3: "flask",
    4: "rub",
    5: "bones",
    6: "rusty knife",
    7: "nowhere",
}


def play(game: Game, *commands: str) -> str:
    out = ""
    for command in commands:
        step = game.execute(command)
        out += step + "\n"
        assert "MissingAction" not in step
    return out


def test_the_end_game_from_the_stairs_to_the_treasury() -> None:
    game = make_game()
    game.user = "RANDY"
    game.state.thief_active = False
    game.set_flag("END-GAME", True)
    game.state.location = "TSTRS"
    for object_id in ("LAMP", "SWORD"):
        game.remove(object_id)
    game.state.contents[PLAYER] = ["LAMP", "SWORD"]

    # the beam, and the button that opens the mirror while the beam is broken
    out = play(game, "down", "north", "put sword in beam", "south", "push button", "north")
    assert "The button becomes depressed." in out
    assert game.flag("MIRROR-OPEN")
    play(game, "north", "enter")
    assert game.state.location == "INMIR"

    # turn the box to face north, and slide it past the Guardians with the mirror shut
    play(game, "raise short pole", "push red panel", "push red panel")
    assert game.state.mdir == 0 and not game.flag("MIRROR-OPEN")
    play(game, "push short pole")
    for _ in range(3):
        play(game, "push mahogany wall")
    assert game.state.mloc == "MRD"
    assert not game.finished

    # turn it round again and leave by the pine door, into the dungeon entrance
    play(game, "raise short pole", *["push red panel"] * 4, "push short pole")
    assert game.state.mdir == 180
    out = play(game, "push pine wall", "exit")
    assert "As you leave, the door swings shut." in out
    assert game.state.location == "FDOOR"

    # the three questions
    play(game, "knock on door")
    while game.state.questions:
        answer = ANSWERS[game.state.questions[0]]
        last = len(game.state.questions) == 1
        play(game, f'answer "{answer}"')
        if last:
            break
    assert game.bit("QDOOR", "OPENBIT")
    out = play(game, "north", 'tell master "follow me"')
    assert game.state.location == "BDOOR"

    # the cells: bring the fourth into the slot, then have the master push the button once
    # more while you are in it, which sends you into the cell with the bronze door
    play(game, "north", "west", "north", "north")
    assert game.state.location == "PARAP"
    play(game, "turn dial to four", "push button", "turn dial to five", 'tell master "stay"')
    assert game.state.lcell == 4
    play(game, "south", "open door", "south")
    assert game.state.location == "CELL"
    out = play(game, 'tell master "push button"')
    assert game.state.location == "NCELL" and game.state.lcell == 5
    out = play(game, "open bronze door", "north")
    assert "As you gleefully examine your new-found riches" in out
    assert game.finished
    assert game.state.eg_score > 0
