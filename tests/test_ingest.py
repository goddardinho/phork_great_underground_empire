from __future__ import annotations

import json
from pathlib import Path

import pytest

from phork.ingest.common import DEFAULT_SOURCE, IngestError
from phork.ingest.mdl import Atom, Form, Gref, MdlSyntaxError, Seq, Tagged, read_all
from phork.ingest.rooms import DEFAULT_OUTPUT, extract_rooms

SNIPPET = """
<PSETG NOTREE #NEXIT "No tree here.">
<PSETG DESC "A field.">
<SETG DOOR1 <DOOR "FDOOR" "AAAAA" "BBBBB">>
<ROOM "AAAAA" ,DESC "Field A"
  <EXIT "UP" ,NOTREE "EAST" "BBBBB" "DOWN" ,DOOR1
        "WEST" <CEXIT "FLAG1" "BBBBB" "Nope." T SOME-FN>>
  (<GET-OBJ "THING">)
  ROOM-FN
  <+ ,RLANDBIT ,RLIGHTBIT>
  (RGLOBAL ,HOUSEBIT RVAL 10)>
;"a comment that is discarded"
<ROOM "BBBBB" "" "Field B" <EXIT "WEST" "AAAAA" "UP" "AAAAA"> ()>
"""


def test_reader_value_types() -> None:
    forms = list(read_all('<A "s\\"q" 12 ,G #T "x" (1) ;"skip" B>'))
    assert forms == [
        Form((Atom("A"), 's"q', 12, Gref("G"), Tagged("T", "x"), Seq((1,)), Atom("B")))
    ]


def test_reader_skips_page_break_backslash() -> None:
    assert list(read_all("<A>\n\\\n<B>")) == [Form((Atom("A"),)), Form((Atom("B"),))]


def test_reader_rejects_unbalanced_input() -> None:
    with pytest.raises(MdlSyntaxError):
        list(read_all("<A <B>"))


def test_extract_rooms_resolves_constants_and_exit_kinds() -> None:
    a, b = extract_rooms(SNIPPET)
    assert a["description"] == "A field."
    assert a["flags"] == ["RLANDBIT", "RLIGHTBIT"]
    assert (a["global_bits"], a["value"], a["objects"], a["action"]) == (
        ["HOUSEBIT"],
        10,
        ["THING"],
        "ROOM-FN",
    )
    exits = a["exits"]
    assert exits["up"] == {"type": "blocked", "message": "No tree here."}
    assert exits["east"] == {"type": "room", "to": "BBBBB"}
    assert exits["down"]["type"] == "door" and exits["down"]["to"] == "BBBBB"
    assert exits["west"]["flag_initial"] is True and exits["west"]["action"] == "SOME-FN"
    assert b["description"] is None and b["action"] is None and b["flags"] == []


def test_door_seen_from_either_side() -> None:
    text = SNIPPET.replace(
        '<ROOM "BBBBB" "" "Field B" <EXIT "WEST" "AAAAA" "UP" "AAAAA">',
        '<ROOM "BBBBB" "" "Field B" <EXIT "WEST" "AAAAA" "UP" ,DOOR1>',
    )
    assert extract_rooms(text)[1]["exits"]["up"]["to"] == "AAAAA"


def test_exit_to_unknown_room_is_rejected() -> None:
    with pytest.raises(IngestError, match="unknown room"):
        extract_rooms('<ROOM "A" "d" "n" <EXIT "NORTH" "ZZZZZ">>')


@pytest.mark.skipif(not DEFAULT_SOURCE.exists(), reason="zork_mtl_source not checked out")
def test_real_source_yields_196_consistent_rooms_and_matches_committed_data() -> None:
    rooms = extract_rooms(DEFAULT_SOURCE.read_text(encoding="utf-8"))
    assert len(rooms) == 196
    assert rooms[0]["id"] == "WHOUS"
    committed = json.loads(Path(DEFAULT_OUTPUT).read_text(encoding="utf-8"))
    assert committed["rooms"] == rooms, "rooms.json is stale: run python -m phork.ingest.rooms"
