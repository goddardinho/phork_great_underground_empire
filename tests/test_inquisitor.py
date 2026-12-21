from __future__ import annotations

import pytest

from phork.actions.inquisitor import QUESTIONS, is_correct
from phork.engine import Game
from phork.engine.parser import Command
from phork.model import PLAYER
from tests.helpers import MDL_DIR, make_game, needs_source


def at(room: str = "FDOOR", *carried: str) -> Game:
    game = make_game()
    game.state.location = room
    game.state.thief_active = False
    game.user = "RANDY"
    game.set_flag("END-GAME", True)
    for object_id in carried:
        game.remove(object_id)
    game.state.contents[PLAYER] = list(carried)
    return game


def ready(*questions: int) -> Game:
    """A game at the door after the knock, with these questions to answer."""
    game = at()
    game.execute("knock on door")
    game.state.questions = list(questions)
    return game


def test_the_door_and_its_panel() -> None:
    game = at()
    out = game.execute("look")
    assert out.startswith(
        "Dungeon Entrance\nYou are in a north-south hallway which ends in a large"
    )
    assert out.endswith("panel is closed and the door is closed.")
    assert game.execute("open door") == "The door won't budge."
    assert game.execute("close door") == "The door won't budge."


def test_knocking_starts_the_questions_once() -> None:
    game = at()
    out = game.execute("knock on door")
    assert out.startswith("The knock reverberates along the hall.")
    assert out.endswith("'" + QUESTIONS[game.state.questions[0]].text + "'")
    assert game.flag("INQSTART") and len(set(game.state.questions)) == 3
    assert game.state.clocks["INQIN"].enabled
    assert game.execute("knock on door").startswith("There is no answer.")
    assert "panel is open and the door is closed." in game.execute("look")


def test_the_questions_depend_on_the_name_and_the_spell() -> None:
    chosen = set()
    for user in ("RANDY", "RANDY", "MIKE", "ANNE"):
        game = at()
        game.user = user
        game.execute("knock on door")
        chosen.add(tuple(game.state.questions))
    assert len(chosen) >= 2
    game = at()
    game.user = "RANDY"
    game.execute("knock on door")
    again = at()
    again.user = "RANDY"
    again.execute("knock on door")
    assert game.state.questions == again.state.questions


def test_the_question_is_repeated_every_two_moves() -> None:
    game = ready(0, 1, 2)
    game.state.clocks["INQIN"].tick = 1
    out = game.execute("wait")
    assert "The booming voice asks:\n'From which room can one enter the robber's hideaway" in out
    assert game.state.clocks["INQIN"].tick == 1  # re-armed to two, then this move


def test_answering_all_three_opens_the_door() -> None:
    game = ready(0, 1, 2)
    assert game.execute('answer "temple"').startswith("The dungeon master says 'Excellent'.\n")
    out = game.execute('answer "the forest"')
    assert out.endswith("'" + QUESTIONS[2].text + "'")
    assert not game.bit("QDOOR", "OPENBIT")
    out = game.execute('answer "30003"')
    assert "You are indeed a\nmaster of lore." in out
    assert game.bit("QDOOR", "OPENBIT")
    assert not game.state.clocks["INQIN"].enabled
    assert game.execute("look").endswith("panel is closed and the door is open.")
    assert game.execute('answer "30003"').startswith("The dungeon master says 'Excellent'.")


def test_wrong_answers_are_counted() -> None:
    game = ready(0, 1, 2)
    out = game.execute('answer "xyz"')
    assert out.startswith("The dungeon master says 'You are wrong. You have four more chances.'")
    out = game.execute('answer "xyz"')
    assert "You have three more chances.'" in out
    assert "two more chances.'" in game.execute('answer "xyz"')
    assert "You have one more chance.'" in game.execute('answer "xyz"')
    out = game.execute('answer "xyz"')
    assert out.startswith(
        "The dungeon master says 'You are wrong.\" The dungeon master,\nobviously"
    )
    assert out.endswith("With\nthat, he departs.")
    assert not game.state.clocks["INQIN"].enabled
    assert game.execute('answer "temple"') == "There is no reply."
    assert not game.bit("QDOOR", "OPENBIT")


def test_the_count_starts_again_with_each_question() -> None:
    game = ready(0, 1, 2)
    game.execute('answer "xyz"')
    game.execute('answer "xyz"')
    game.execute('answer "temple"')
    assert game.state.nqatt == 0
    assert "four more chances" in game.execute('answer "xyz"')


@pytest.mark.parametrize(
    ("question", "good", "bad"),
    [
        (0, ["temple", "the temple", "a temple"], ["forest", "altar", ""]),
        (1, ["forest"], ["temple"]),
        (2, ["30003"], ["30004"]),
        (3, ["flask", "the flask", "glass flask"], ["bottle", "lamp", "take flask"]),
        (4, ["rub"], ["feel", "kick", "mirror"]),
        (5, ["bones", "skeleton", "the bones"], ["flask"]),
        (6, ["rusty knife"], ["knife", "nasty knife", "sword", "rusty"]),
        (7, ["none", "nowhere"], ["temple"]),
    ],
)
def test_what_counts_as_the_answer(question: int, good: list[str], bad: list[str]) -> None:
    game = at()
    from phork.engine.parser import lex

    for answer in good:
        assert is_correct(game, lex(answer)[0], QUESTIONS[question]), answer
    for answer in bad:
        assert not is_correct(game, lex(answer)[0], QUESTIONS[question]), answer


def test_answers_to_nobody_are_not_heard() -> None:
    game = at("MRD")
    assert game.execute('answer "temple"') == "No one seems to be listening."
    game = at()
    game.set_flag("END-GAME", False)
    assert game.execute('answer "temple"') == "No one seems to be listening."


def test_answering_before_the_knock() -> None:
    assert at().execute('answer "temple"') == "There is no reply."


@needs_source
def test_the_questions_are_the_sources() -> None:
    text = (MDL_DIR / "dung.mud").read_text(encoding="latin-1")
    block = text.split("END GAME QUESTIONS", 1)[1]
    found = []
    for part in block.split("<ADD-QUESTION")[1:]:
        quoted = part.split('"')[1]
        found.append(" ".join(quoted.split()))
    assert found == [" ".join(q.text.split()) for q in QUESTIONS]


def test_the_ordinary_doors_cannot_be_opened() -> None:
    game = make_game()
    game.state.location = "LROOM"
    game.insert("SDOOR", "R:LROOM")
    assert game.execute("open stone door") == "The door cannot be opened."
    assert game.apply_object("SDOOR", Command(verb="BURN", prso="SDOOR"))
    assert game.flush() == "You cannot burn this door.\n"
    game.perform_verb("MUNG", "SDOOR")
    assert game.flush().strip() in game.world.strings["DOORMUNGS"]


def test_the_strange_passage_does_nothing() -> None:
    game = make_game()
    game.state.location = "BLROO"
    assert game.apply_room_action("BLROO", "GO-IN") is False
