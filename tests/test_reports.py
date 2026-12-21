from __future__ import annotations

import datetime
import random

from phork.engine import Game
from phork.engine.services import MemoryStore
from phork.model import load_world
from tests.helpers import WORLD_PATH, make_game

WHEN = datetime.datetime(2026, 3, 7, 15, 4)


def game_with(answers: list[str] | None = None) -> tuple[Game, MemoryStore, list[str]]:
    shown: list[str] = []
    queue = list(answers or [])
    store = MemoryStore()

    def reader(text: str) -> str:
        shown.append(text)
        return queue.pop(0) if queue else ""

    game = Game(
        load_world(WORLD_PATH),
        rng=random.Random(0),
        store=store,
        reader=reader,
        user="RANDY",
        now=lambda: WHEN,
    )
    return game, store, shown


def test_the_version_says_when_the_game_was_made() -> None:
    game, _, _ = game_with()
    assert game.execute("version") == "This Zork created March 7, 2026."


def test_help_files_are_printed_between_blank_lines() -> None:
    game, store, _ = game_with()
    assert game.execute("help") == "File not found."
    store.write("MADADV.HELP", "Type commands.\nGood luck.\n\x03junk")
    assert game.execute("help") == "\nType commands.\nGood luck.\n"
    assert game.execute("?") == "\nType commands.\nGood luck.\n"
    store.write("MADADV.INFO", "About.")
    store.write("MADADV.DOC", "Manual.")
    assert game.execute("info") == "\nAbout."
    assert game.execute("doc") == "\nManual."


def test_help_files_cannot_send_escape_sequences() -> None:
    game, store, _ = game_with()
    store.write("MADADV.HELP", "Hello\x1b[2J\x07 there\r\n\tIndented\x9b")
    assert game.execute("help") == "\nHello[2J there\n\tIndented"


def test_name_shows_and_sets_the_save_file() -> None:
    game, store, _ = game_with()
    assert game.execute("name") == "SAVE"
    # the parser reads every word, so only a buzz word can stand in the third place
    assert game.execute("name a today") == "Ok."
    assert game.execute("name") == "TODAY"
    assert game.execute("save") == "Saving.\nSaved."
    assert "ZORK.TODAY" in store.files


def test_a_bug_report_is_appended_to_the_bug_file() -> None:
    game, store, shown = game_with(["The mailbox is rude.", "It will not stop.\x1bignored", "x"])
    game.state.score, game.state.deaths = 5, 1
    assert game.execute("bug") == "Bug recorded.  Thank you."
    assert shown[0] == "Hold on...\nBug (terminate with altmode): \n"
    assert store.files["ZORK.BUG"] == (
        "\n\n********\t\tBUG     REPORT\t         **********\n"
        "This Zork created March 7, 2026.\n"
        "\tRANDY\t March 7 at 3:04 PM\n"
        "Played for 0 seconds.\n"
        "5 points, 1 move, 1 death.  In West of House. Griping.\n"
        "\nText:\n"
        "The mailbox is rude.\nIt will not stop.\n"
    )


def test_a_feature_request_has_its_own_words() -> None:
    game, store, shown = game_with(["More grues."])
    game.state.globals["TROLL-FLAG"] = True
    game.state.globals["RAINBOW"] = True
    assert game.execute("feature") == "Feature recorded.  Feel free."
    assert shown[0].startswith("Hold on...\nFeature (terminate")
    report = store.files["ZORK.BUG"]
    assert "FEATURE    REQUEST" in report and "\n/TR/RA\nText:\nMore grues.\n" in report


def test_an_empty_report_records_nothing() -> None:
    game, store, shown = game_with([""])
    assert game.execute("bug") == ""
    assert shown == ["Hold on...\nBug (terminate with altmode): \n"]
    assert store.files.get("ZORK.BUG", "") == ""
    assert make_game().execute("bug") == "Hold on...\nBug (terminate with altmode): "


def test_a_report_that_cannot_be_filed() -> None:
    game, store, _ = game_with(["text"])
    store.append = lambda name, text: False  # type: ignore[method-assign]
    assert game.execute("bug") == "Hold on...\nBug report not possible?"


def test_a_report_longer_than_the_buffer_is_cut() -> None:
    game, store, _ = game_with(["x" * 3500])
    assert game.execute("bug") == "Bug too long?\nBug recorded.  Thank you."
    assert store.files["ZORK.BUG"].endswith("Text:\n" + "x" * 3000 + "\n")
