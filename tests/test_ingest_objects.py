from __future__ import annotations

import pytest

from phork.ingest.common import DEFAULT_SOURCE, IngestError, Json
from phork.ingest.objects import extract_objects
from tests.helpers import needs_source

SNIPPET = """
<PSETG GREEK "It is all Greek to me.">
<GOBJECT DWINDOW ["WINDO"] [] "window" ,OVISON <>>
<GOBJECT <> ["IT" "THAT"] [] "random object" <+ ,OVISON ,NDESCBIT>>
<OBJECT ["BOX" "CHEST"] ["SMALL" "OAK"] "box" <+ ,OVISON ,CONTBIT ,OPENBIT>
        BOX-FN (<GET-OBJ "COIN">)
        (ODESC1 "There is a box here." OSIZE 10 OREAD ,GREEK OFMSGS ,BOX-MELEE OGLOBAL 0
         OLINT (0 <CLOCK-DISABLE <CLOCK-INT ,BOXIN 50>>))>
<SETG HIDDEN <OBJECT ["COIN"] [] "coin" <+ ,OVISON ,TAKEBIT>>>
<OBJECT ["WINDO"] [] "window" <+ ,OVISON ,DOORBIT> WINDOW-FUNCTION>
<ROOM "AAAAA" "d" "Field" <EXIT "NORTH" "AAAAA"> (<GET-OBJ "BOX">)>
"""


def by_id(objects: list[Json]) -> dict[str, Json]:
    return {str(o["id"]): o for o in objects}


def test_object_fields_and_symbolic_props() -> None:
    box = by_id(extract_objects(SNIPPET))["BOX"]
    assert box["names"] == ["BOX", "CHEST"] and box["adjectives"] == ["SMALL", "OAK"]
    assert box["flags"] == ["OVISON", "CONTBIT", "OPENBIT"]
    assert (box["action"], box["contents"], box["scope"]) == ("BOX-FN", ["COIN"], "local")
    props = box["props"]
    assert isinstance(props, dict)
    assert props["ODESC1"] == "There is a box here." and props["OSIZE"] == 10
    assert props["OREAD"] == "It is all Greek to me."
    assert props["OFMSGS"] == {"ref": "BOX-MELEE"} and "OGLOBAL" not in props
    clock_int = {"call": "CLOCK-INT", "args": [{"ref": "BOXIN"}, 50]}
    assert props["OLINT"] == [0, {"call": "CLOCK-DISABLE", "args": [clock_int]}]


def test_global_objects_and_nested_definitions() -> None:
    objs = by_id(extract_objects(SNIPPET))
    assert objs["IT"]["scope"] == "global" and objs["IT"]["global_bit"] is None
    assert objs["IT"]["flags"] == ["OVISON", "NDESCBIT"]
    assert "COIN" in objs  # defined inside a <SETG ...> wrapper


def test_later_definition_replaces_earlier_one() -> None:
    window = by_id(extract_objects(SNIPPET))["WINDO"]
    assert window["redefined"] is True and window["scope"] == "local"
    assert window["global_bit"] is None and window["action"] == "WINDOW-FUNCTION"


def test_flags_set_after_a_definition_are_applied() -> None:
    changes = '<TRO <FIND-OBJ "COIN"> ,TAKEBIT>\n<TRO <FIND-OBJ "COIN"> ,OPENBIT>\n'
    changes += '<TRZ <FIND-OBJ "COIN"> ,OVISON>\n'
    coin = by_id(extract_objects(SNIPPET + changes))["COIN"]
    assert coin["flags"] == ["TAKEBIT", "OPENBIT"]
    with pytest.raises(IngestError, match="undefined object"):
        extract_objects(SNIPPET + '<TRO <FIND-OBJ "NOPE"> ,OPENBIT>')


def test_undefined_reference_is_rejected() -> None:
    with pytest.raises(IngestError, match="undefined objects"):
        extract_objects(SNIPPET.replace('(<GET-OBJ "BOX">)', '(<GET-OBJ "NOPE">)'))


@needs_source
def test_real_source_yields_253_objects() -> None:
    objects = extract_objects(DEFAULT_SOURCE.read_text(encoding="utf-8"))
    assert len(objects) == 253
    mailbox = by_id(objects)["MAILB"]
    assert mailbox["contents"] == ["ADVER"] and "CONTBIT" in mailbox["flags"]
