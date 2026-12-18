from __future__ import annotations

import pytest

from phork.ingest.common import DEFAULT_SOURCE, IngestError
from phork.ingest.mdl import Atom, Form, Gref, MdlSyntaxError, Seq, Tagged, read_all
from phork.ingest.rooms import extract_room_order, extract_rooms
from tests.helpers import needs_source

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
    assert b["description"] is None and b["action"] is None
    assert b["flags"] == ["RLANDBIT"]  # the default of ROOM when no bits are named


def test_door_seen_from_either_side() -> None:
    text = SNIPPET.replace(
        '<ROOM "BBBBB" "" "Field B" <EXIT "WEST" "AAAAA" "UP" "AAAAA">',
        '<ROOM "BBBBB" "" "Field B" <EXIT "WEST" "AAAAA" "UP" ,DOOR1>',
    )
    assert extract_rooms(text)[1]["exits"]["up"]["to"] == "AAAAA"


def test_exit_to_unknown_room_is_rejected() -> None:
    with pytest.raises(IngestError, match="unknown room"):
        extract_rooms('<ROOM "A" "d" "n" <EXIT "NORTH" "ZZZZZ">>')


@needs_source
def test_real_source_yields_196_consistent_rooms() -> None:
    rooms = extract_rooms(DEFAULT_SOURCE.read_text(encoding="utf-8"))
    assert len(rooms) == 196
    assert rooms[0]["id"] == "WHOUS"


ORDER_SNIPPET = """
<SETG HERE <GET-ROOM "START">>
<DEFINE LATER () <GET-ROOM "NEVER">>
<ROOM "START" "" "Start" <EXIT "NORTH" "BBBBB" "EAST" <CEXIT "F" "CCCCC" "No.">
                           "WEST" <DOOR "D" "START" "DDDDD">> ()>
<ROOM "BBBBB" "" "B" <EXIT "SOUTH" "START" "UP" "EEEEE"> ()>
"""


def test_rooms_list_is_newest_first_and_exits_are_created_before_their_room() -> None:
    # creation order: START (by SETG), BBBBB, CCCCC, DDDDD, then EEEEE; code in DEFINE is skipped
    assert extract_room_order(ORDER_SNIPPET) == ["EEEEE", "DDDDD", "CCCCC", "BBBBB", "START"]


@needs_source
def test_real_rooms_list_covers_every_room() -> None:
    text = DEFAULT_SOURCE.read_text(encoding="utf-8")
    order = extract_room_order(text)
    assert sorted(order) == sorted(r["id"] for r in extract_rooms(text))
    # The player's ADV structure creates WHOUS before the rooms its exits name (NHOUS, ...).
    assert order.index("WHOUS") > order.index("NHOUS")


DOOR_SNIPPET = """
<ROOM "AAAAA" "" "A" <EXIT "DOWN" <DOOR "GATE" "AAAAA" "BBBBB" "Shut from above." FN1>> ()>
<ROOM "BBBBB" "" "B" <EXIT "UP" <DOOR "GATE" "AAAAA" "BBBBB" "Shut from below." FN2>> ()>
<ROOM "CCCCC" "" "C" <EXIT "NORTH" <DOOR "GATE" "CCCCC" "DDDDD" "Another gate.">> ()>
<ROOM "DDDDD" "" "D" <EXIT "SOUTH" "CCCCC"> ()>
"""


def test_a_door_named_again_by_the_other_room_keeps_its_first_message_and_routine() -> None:
    rooms = {r["id"]: r for r in extract_rooms(DOOR_SNIPPET)}
    down, up = rooms["AAAAA"]["exits"]["down"], rooms["BBBBB"]["exits"]["up"]
    assert (down["message"], down["action"]) == ("Shut from above.", "FN1")
    assert (up["message"], up["action"]) == ("Shut from above.", "FN1")  # the same DOOR
    # the same door object between two other rooms is a different door
    assert rooms["CCCCC"]["exits"]["north"]["message"] == "Another gate."


@needs_source
def test_the_grating_is_one_door_with_one_message() -> None:
    rooms = {r["id"]: r for r in extract_rooms(DEFAULT_SOURCE.read_text(encoding="utf-8"))}
    message = "You can't go through the closed grating."
    assert rooms["CLEAR"]["exits"]["down"]["message"] == message
    assert rooms["MGRAT"]["exits"]["up"]["message"] == message
