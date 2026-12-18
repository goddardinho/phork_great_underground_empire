from __future__ import annotations

import pytest

from phork.ingest.common import DEFAULT_SOURCE, IngestError
from phork.ingest.mdl import Atom, Form, Seq, read_all
from phork.ingest.melee import extract_melee
from tests.helpers import needs_source

SNIPPET = """
<PSETG SWORD-MELEE
  '![![["Your swing misses the " D "."] ["You charge."]!]
     ![["It dies."]]
     ![["It slips from your " W ", " A "."]]!]>
<PSETG DEF1 <UVECTOR ,MISSED ,STAGGER ,KILLED>>
<PSETG DEF2A <UVECTOR ,MISSED ,KILLED>>
<PSETG DEF2B <UVECTOR ,STAGGER ,KILLED>>
<PSETG DEF3A <UVECTOR ,MISSED>>
<PSETG DEF3B <UVECTOR ,STAGGER>>
<PSETG DEF3C <UVECTOR ,KILLED>>
<PSETG DEF1-RES <UVECTOR ,DEF1 <REST ,DEF1> <REST ,DEF1 2>>>
<PSETG DEF2-RES <UVECTOR ,DEF2A ,DEF2B <REST ,DEF2B>>>
<PSETG DEF3-RES <UVECTOR ,DEF3A ,DEF3B ,DEF3C>>
<SETG VILLAINS (<GET-OBJ "TROLL"> <GET-OBJ "THIEF">)>
<SETG BEST-WEAPONS [<GET-OBJ "TROLL"> <GET-OBJ "SWORD"> 1 <GET-OBJ "THIEF"> <GET-OBJ "KNIFE"> 2]>
"""


def test_a_uvector_is_read_as_a_sequence() -> None:
    (form,) = read_all("<A '![![1 2 !] ![3] !] B>")
    assert isinstance(form, Form)
    assert form.items == (Atom("A"), Seq((Seq((1, 2)), Seq((3,)))), Atom("B"))


def test_remarks_keep_text_and_the_three_placeholders() -> None:
    melee = extract_melee(SNIPPET)
    groups = melee["messages"]["SWORD-MELEE"]
    assert groups[0] == [["Your swing misses the ", {"var": "D"}, "."], ["You charge."]]
    assert groups[2] == [["It slips from your ", {"var": "W"}, ", ", {"var": "A"}, "."]]


def test_result_tables_are_cut_the_way_rest_cuts_them() -> None:
    results = extract_melee(SNIPPET)["results"]
    assert results["DEF1-RES"] == [
        ["MISSED", "STAGGER", "KILLED"],
        ["STAGGER", "KILLED"],
        ["KILLED"],
    ]
    assert results["DEF2-RES"] == [["MISSED", "KILLED"], ["STAGGER", "KILLED"], ["KILLED"]]


def test_villains_and_their_best_weapons() -> None:
    melee = extract_melee(SNIPPET)
    assert melee["villains"] == ["TROLL", "THIEF"]
    assert melee["best_weapons"] == [["TROLL", "SWORD", 1], ["THIEF", "KNIFE", 2]]


def test_missing_tables_are_rejected() -> None:
    with pytest.raises(IngestError, match="not all found"):
        extract_melee('<PSETG X-MELEE \'![![["a"]!]!]>')


@needs_source
def test_real_source_tables() -> None:
    melee = extract_melee(DEFAULT_SOURCE.read_text(encoding="utf-8"))
    assert melee["villains"] == ["TROLL", "THIEF", "CYCLO"]
    assert sorted(melee["messages"]) == [
        "CYCLOPS-MELEE",
        "KNIFE-MELEE",
        "SWORD-MELEE",
        "THIEF-MELEE",
        "TROLL-MELEE",
    ]
    assert [len(row) for row in melee["results"]["DEF1-RES"]] == [13, 12, 11]
    assert all(len(groups) in (7, 9) for groups in melee["messages"].values())
