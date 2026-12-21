from __future__ import annotations

import random
from pathlib import Path

from phork.engine import Game
from phork.engine.services import DirectoryStore, FileStore, MemoryStore
from phork.model import State, load_world
from tests.helpers import WORLD_PATH, make_game

SCORE_LINES = (
    "\nYour score would be 0 [total of 616 points], in 1 move.\n"
    "This score gives you the rank of Beginner.\n"
)


def game_with(
    answers: list[str] | None = None, store: FileStore | None = None
) -> tuple[Game, list[str]]:
    """A game whose questions are answered from `answers`; the text shown before each is kept."""
    shown: list[str] = []
    queue = list(answers or [])

    def reader(text: str) -> str:
        shown.append(text)
        return queue.pop(0)

    game = Game(load_world(WORLD_PATH), rng=random.Random(0), store=store, reader=reader)
    return game, shown


def test_quit_asks_and_a_yes_ends_the_game() -> None:
    game, shown = game_with(["Yes please"])
    assert game.execute("quit") == ""
    assert shown == [SCORE_LINES + "Do you wish to leave the game? (Y is affirmative): \n"]
    assert game.finished


def test_any_other_answer_means_no() -> None:
    for answer in ("n", "", "maybe", " y"):
        game, _ = game_with([answer])
        assert game.execute("q") == "OK." and not game.finished, answer
    assert game_with(["T"])[0].execute("quit") == "" and game_with(["t"])[0].execute("quit") == ""


def test_without_a_reader_there_is_nobody_to_ask() -> None:
    game = make_game()
    assert game.execute("quit").endswith("(Y is affirmative): \nOK.") and not game.finished


def test_restart_begins_again_when_confirmed() -> None:
    game, shown = game_with(["y"])
    for line in ("north", "east", "open window"):
        game.execute(line)
    out = game.execute("restart")
    assert out.startswith("Restarting.\nWest of House\n")
    fresh = State.initial(game.world)
    fresh.seen_rooms.add("WHOUS")  # the first room has been described
    assert game.state == fresh
    assert shown[0].endswith("Do you wish to restart? (Y is affirmative): \n")
    declined, _ = game_with(["no"])
    declined.execute("north")
    assert declined.execute("restart") == ""  # the question was shown; no "OK." as in quit
    assert declined.state.location == "NHOUS"


def test_save_writes_the_state_and_the_game_goes_on() -> None:
    store = MemoryStore()
    game = make_game()
    game.store = store
    game.execute("north")
    assert game.execute("save") == "Saving.\nSaved."
    assert not game.finished and "ZORK.SAVE" in store.files
    assert game.execute("east").startswith("Behind House")  # still playing
    assert '"location": "NHOUS"' in store.files["ZORK.SAVE"]  # the file holds the save point


def test_restore_brings_back_the_saved_state_and_describes_the_room() -> None:
    store = MemoryStore()
    first = make_game()
    first.store = store
    for line in ("open mailbox", "take leaflet", "north", "east"):
        first.execute(line)
    first.execute("save")
    second = make_game()
    second.store = store
    out = second.execute("restore")
    assert out.startswith("Restored.\nBehind House\n")
    saved = State.from_dict(first.state.to_dict())
    assert second.state == saved and second.state.location == "EHOUS"
    assert second.execute("inventory") == "You are carrying:\nA leaflet"


def test_restore_failures() -> None:
    game = make_game()
    assert game.execute("restore") == "Restore failed."  # no such file
    game.store.write("ZORK.SAVE", "not json at all")
    assert game.execute("restore").startswith("Restore failed.\nWest of House")
    game.store.write("ZORK.SAVE", '{"version": 99, "state": {}}')
    assert game.execute("restore").startswith(
        "ERROR--Save file is incompatible with this version of Dungeon.\nRestore failed."
    )
    assert game.state.location == "WHOUS"  # nothing was lost


def test_no_saves_into_or_out_of_the_end_game() -> None:
    game = make_game()
    game.state.seen_rooms.add("TSTRS")
    assert game.execute("save") == "Saves not permitted from end game."
    assert game.execute("restore") == "Restores not permitted into end game."
    assert not game.finished


def test_scripting_copies_commands_and_replies_to_a_file() -> None:
    game = make_game()
    game.user = "RANDY"
    assert game.execute("script") == "Scripting to <RANDY>ZORK.SCRIPT"
    assert game.execute("script") == "You are already scripting."
    game.execute("inventory")
    assert game.execute("unscript") == "Scripting off."
    game.execute("look")
    assert game.store.read("ZORK.SCRIPT") == (
        "> script\nScripting to <RANDY>ZORK.SCRIPT\n\n"
        "> script\nYou are already scripting.\n\n"
        "> inventory\nYou are empty handed.\n\n"
    )
    assert game.execute("unscript") == "Scripting wasn't on."


def test_saving_stops_the_script() -> None:
    game = make_game()
    game.execute("script")
    assert game.execute("save") == "Scripting off.\nSaving.\nSaved."


def test_a_directory_store_keeps_files_in_its_directory(tmp_path: Path) -> None:
    store = DirectoryStore(tmp_path / "saves")
    assert store.read("ZORK.SAVE") is None
    assert store.write("ZORK.SAVE", "one") and store.append("ZORK.SAVE", "two")
    assert store.read("ZORK.SAVE") == "onetwo"
    assert not store.write("../escape", "x") and not (tmp_path / "escape").exists()
    assert store.read("../saves/../ZORK.SAVE") is None


def test_a_directory_store_survives_odd_names_and_files(tmp_path: Path) -> None:
    store = DirectoryStore(tmp_path)
    assert not store.write("ZORK\0SAVE", "x") and store.read("ZORK\0SAVE") is None
    (tmp_path / "ZORK.SAVE").write_bytes(b"\xff\xfe not utf-8")
    assert store.read("ZORK.SAVE") is None


def test_restoring_a_damaged_save_fails_without_crashing() -> None:
    game, _ = game_with(store=MemoryStore())
    for text in (
        "[]",
        '{"version": 1, "state": []}',
        '{"version": 1, "state": {"location": "LROOM", "contents": []}}',
    ):
        game.store.write("ZORK.SAVE", text)
        assert game.execute("restore").startswith("Restore failed.")


def test_a_restored_save_cannot_carry_control_characters() -> None:
    store = MemoryStore()
    game = make_game()
    game.store = store
    game.state.odesc1["LAMP"] = "A lamp.\x1b[2J\x07"
    game.execute("save")
    other = make_game()
    other.store = store
    assert "Restored." in other.execute("restore")
    assert other.state.odesc1["LAMP"] == "A lamp.[2J"
