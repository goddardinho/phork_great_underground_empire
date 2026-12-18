from __future__ import annotations

import pytest

from phork.ingest.clocks import extract_clocks
from phork.ingest.common import DEFAULT_SOURCE, IngestError
from phork.ingest.objects import extract_objects
from tests.helpers import needs_source

SNIPPET = """
<OR <LOOKUP "COMPILE" <ROOT>>
    <PROG ()
        <CEVENT 0 LANTERN T "LNTIN">
        <CEVENT 0 CYCLOPS T "CYCIN" T>
        <CEVENT 0 MATCH-FUNCTION <> MATIN>>>
<OBJECT ["LAMP"] [] "lamp" ,OVISON LANTERN ()
        (OLINT [0 <CLOCK-DISABLE <CLOCK-INT ,LNTIN 350>>])>
<OBJECT ["MATCH"] [] "match" ,OVISON MATCH-FUNCTION ()
        (OLINT [0 <CLOCK-ENABLE <CLOCK-INT ,MATIN 7>>])>
"""


def clocks(source: str = SNIPPET) -> dict[str, object]:
    return extract_clocks(source, extract_objects(source))


def test_events_come_from_the_cevent_table_and_olint_sets_the_start() -> None:
    result = clocks()
    events = {e["id"]: e for e in result["events"]}  # type: ignore[attr-defined]
    assert events["LNTIN"] == {
        "id": "LNTIN",
        "action": "LANTERN",
        "tick": 350,
        "enabled": False,
        "death": False,
    }
    assert events["CYCIN"]["death"] is True and events["CYCIN"]["tick"] == 0
    assert (events["MATIN"]["tick"], events["MATIN"]["enabled"]) == (7, True)


def test_clock_int_registers_new_events_at_the_front() -> None:
    assert clocks()["order"] == ["MATIN", "LNTIN"]


def test_olint_naming_an_unknown_clock_is_rejected() -> None:
    with pytest.raises(IngestError, match="unknown clock"):
        clocks(SNIPPET.replace(",LNTIN 350", ",NOPE 350"))


@needs_source
def test_real_source_lamp_clock() -> None:
    result = extract_clocks(
        DEFAULT_SOURCE.read_text(encoding="utf-8"),
        extract_objects(DEFAULT_SOURCE.read_text(encoding="utf-8")),
    )
    lamp = next(e for e in result["events"] if e["id"] == "LNTIN")
    assert (lamp["action"], lamp["tick"], lamp["enabled"]) == ("LANTERN", 350, False)
    assert result["order"] == ["FUSIN", "CNDIN", "LNTIN"]
