"""Extract clock interrupts: the `<CEVENT tick action flag id [death]>` table in dung.mud.

Objects that burn down (lamp, candles, fuse) start their clock from their OLINT property,
`[0 <CLOCK-DISABLE <CLOCK-INT ,LNTIN 350>>]`. Evaluating those expressions, in object order,
gives each event's initial tick and flag, and the order in which CLOCK-INT registers events
with the clock demon (each new one goes to the front of the list).
"""

from __future__ import annotations

from phork.ingest.common import IngestError, Json
from phork.ingest.mdl import Atom, Form, Value, read_all


def _flag(value: Value | None) -> bool:
    """`T` is true; `<>` (an empty form) or no argument is false."""
    if value is None or (isinstance(value, Form) and not value.items):
        return False
    if isinstance(value, Atom) and value.name == "T":
        return True
    raise IngestError(f"expected T or <>, got {value!r}")


def _cevent_forms(form: Value) -> list[Form]:
    if not isinstance(form, Form):
        return []
    if form.head == "CEVENT":
        return [form]
    return [f for item in form.items for f in _cevent_forms(item)]


def convert_event(form: Form) -> Json:
    args = form.items[1:]
    if len(args) < 4 or not isinstance(args[0], int) or not isinstance(args[1], Atom):
        raise IngestError(f"malformed CEVENT: {form!r}")
    event_id = args[3].name if isinstance(args[3], Atom) else args[3]
    if not isinstance(event_id, str):
        raise IngestError(f"CEVENT without an id: {form!r}")
    return {
        "id": event_id,
        "action": args[1].name,
        "tick": args[0],
        "enabled": _flag(args[2]),
        "death": _flag(args[4] if len(args) > 4 else None),
    }


def _initial_clock(expr: object, events: dict[str, Json], order: list[str]) -> str:
    """Evaluate an OLINT expression and return the id of the event it yields."""
    if isinstance(expr, dict) and "ref" in expr:
        event_id = expr["ref"]
        if event_id not in events:
            raise IngestError(f"OLINT refers to unknown clock {event_id}")
        return str(event_id)
    if not (isinstance(expr, dict) and "call" in expr):
        raise IngestError(f"unrecognised OLINT clock expression {expr!r}")
    call, args = expr["call"], expr["args"]
    if call == "CLOCK-INT":
        event_id = _initial_clock(args[0], events, order)
        if event_id not in order:
            order.insert(0, event_id)
        if len(args) > 2 and args[2]:
            events[event_id]["enabled"] = True
        if len(args) > 1 and isinstance(args[1], int):
            events[event_id]["tick"] = args[1]
        return event_id
    if call in ("CLOCK-ENABLE", "CLOCK-DISABLE"):
        event_id = _initial_clock(args[0], events, order)
        events[event_id]["enabled"] = call == "CLOCK-ENABLE"
        return event_id
    raise IngestError(f"unrecognised OLINT clock call {call}")


def extract_clocks(source: str, objects: list[Json]) -> Json:
    events: dict[str, Json] = {}
    for form in read_all(source):
        for cevent in _cevent_forms(form):
            event = convert_event(cevent)
            events[event["id"]] = event
    order: list[str] = []
    for obj in objects:
        olint = obj["props"].get("OLINT")
        if olint:
            _initial_clock(olint[1], events, order)
    return {"events": list(events.values()), "order": order}
