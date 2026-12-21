from __future__ import annotations

import json

import pytest

from phork.ingest.common import DEFAULT_SOURCE, ENDGAME_SOURCE, IngestError
from phork.ingest.vocabulary import extract_vocabulary
from phork.ingest.world import (
    DEFAULT_OUTPUT,
    assemble,
    canonical_exits,
    extract_strings,
    initial_contents,
    initial_globals,
)
from tests.helpers import needs_source

real_source = needs_source

SNIPPET = """
<PSETG MSG "Hello.">
<PSETG LIST '["one" "two"]>
<PSETG NOT-A-STRING 12>
<ADD-ACTION "TAKE" "Take" [(-1 ROBJS) ["TAKE" TAKE]]>
<VSYNONYM "TAKE" "GET" "HOLD">
<ADD-DIRECTIONS "#!#!#" "NORTH" "EXIT">
<DSYNONYM "NORTH" "N">
<DSYNONYM "EXIT" "OUT" "LEAVE">
<ADD-BUZZ "THE" "A">
<ADD-ZORK PREP "IN" "WITH">
<SYNONYM "WITH" "USING">
"""


def test_strings_keeps_plain_and_list_constants_only() -> None:
    assert extract_strings(SNIPPET) == {"LIST": ["one", "two"], "MSG": "Hello."}


def test_vocabulary_maps_synonyms_to_canonical_words() -> None:
    vocab = extract_vocabulary(SNIPPET)
    assert vocab["verbs"] == {"GET": "TAKE", "HOLD": "TAKE", "TAKE": "TAKE"}
    assert vocab["verb_strings"] == {"TAKE": "Take"}
    assert vocab["directions"] == {
        "EXIT": "EXIT",
        "LEAVE": "EXIT",
        "N": "NORTH",
        "NORTH": "NORTH",
        "OUT": "EXIT",
    }
    words = vocab["words"]
    assert words["IN"] == {"type": "prep", "id": "IN"}
    assert words["USING"] == {"type": "prep", "id": "WITH"}  # a synonym is the same preposition
    assert words["THE"] == {"type": "buzz", "id": "THE"}
    assert words["TAKE"] == {"type": "verb", "id": "TAKE"}  # the verb id the syntax names


def test_exits_are_keyed_by_canonical_direction_first_entry_wins() -> None:
    exits = {"out": {"to": "A"}, "exit": {"to": "B"}, "north": {"to": "C"}}
    assert canonical_exits(exits, {"OUT": "EXIT", "EXIT": "EXIT", "NORTH": "NORTH"}) == {
        "EXIT": {"to": "A"},
        "NORTH": {"to": "C"},
    }


def test_conflicting_initial_flag_values_are_rejected() -> None:
    def room(initial: bool) -> dict[str, object]:
        return {
            "id": "R",
            "exits": {"north": {"type": "conditional", "flag": "F", "flag_initial": initial}},
        }

    assert initial_globals([room(True)]) == {"F": True}
    with pytest.raises(IngestError, match="conflicting"):
        initial_globals([room(True), room(False)])


def test_an_object_cannot_start_in_two_containers() -> None:
    objects = [
        {"id": "A", "contents": ["X"]},
        {"id": "B", "contents": ["X"]},
    ]
    with pytest.raises(IngestError, match="more than one place"):
        initial_contents([], objects)


@real_source
def test_committed_world_matches_a_fresh_assembly() -> None:
    fresh = assemble(
        DEFAULT_SOURCE.read_text(encoding="utf-8"), ENDGAME_SOURCE.read_text(encoding="utf-8")
    )
    committed = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))
    assert committed == fresh, "world.json is stale: run python -m phork.ingest.world"


@real_source
def test_real_world_initial_state() -> None:
    world = assemble(DEFAULT_SOURCE.read_text(encoding="utf-8"))
    assert world["start"] == "WHOUS"
    assert world["contents"]["R:WHOUS"] == ["FDOOR", "MAILB", "MAT"]
    assert world["contents"]["O:MAILB"] == ["ADVER"]
    # Doors and windows between two rooms are listed in both, as in the source.
    assert "WINDO" in world["contents"]["R:EHOUS"] and "WINDO" in world["contents"]["R:KITCH"]
    assert world["globals"]["MAGIC-FLAG"] is False and world["globals"]["EGYPT-FLAG"] is True
    assert world["vocabulary"]["verbs"]["L"] == "LOOK"
    assert world["vocabulary"]["directions"]["OUT"] == "EXIT"
    assert world["vocabulary"]["words"]["ON"] == {"type": "prep", "id": "ON"}
    assert "EXIT" in {d for r in world["rooms"] for d in r["exits"]}
    assert world["strings"]["DUMMY"] == [
        "Look around.",
        "You think it isn't?",
        "I think you've already done that.",
    ]
