"""Extract ROOM definitions from dung.mud into `data/rooms.json`.

Run with: python -m phork.ingest.rooms
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from phork.ingest.mdl import Atom, Form, Gref, Seq, Tagged, Value, read_all

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SOURCE = REPO_ROOT / "zork_mtl_source" / "dung.mud"
DEFAULT_OUTPUT = REPO_ROOT / "src" / "phork" / "data" / "rooms.json"

Json = dict[str, Any]


class IngestError(ValueError):
    pass


def _constant_definition(form: Value) -> tuple[str, Value] | None:
    """<PSETG NAME value> / <SETG NAME value> -> (NAME, value)."""
    if (
        isinstance(form, Form)
        and form.head in {"PSETG", "SETG", "MSETG"}
        and len(form.items) == 3
        and isinstance(form.items[1], Atom)
    ):
        return form.items[1].name, form.items[2]
    return None


def _resolve(value: Value, consts: dict[str, Value]) -> Value:
    seen: set[str] = set()
    while isinstance(value, Gref) and value.name in consts:
        if value.name in seen:
            raise IngestError(f"cyclic constant {value.name}")
        seen.add(value.name)
        value = consts[value.name]
    return value


def _text(value: Value, consts: dict[str, Value], what: str) -> str:
    value = _resolve(value, consts)
    if not isinstance(value, str):
        raise IngestError(f"{what}: expected a string, got {value!r}")
    return value


def _is_empty_form(value: Value) -> bool:
    return isinstance(value, Form) and not value.items


def _bit_names(value: Value, consts: dict[str, Value]) -> list[str]:
    """`,BIT`, `<+ ,BIT1 ,BIT2>` or `<>` -> list of bit names."""
    value = _resolve(value, consts)
    if isinstance(value, Gref):
        return [value.name]
    if _is_empty_form(value):
        return []
    if isinstance(value, Form) and value.head == "+":
        names: list[str] = []
        for item in value.items[1:]:
            names.extend(_bit_names(item, consts))
        return names
    raise IngestError(f"unrecognised bit expression {value!r}")


def _optional_text(value: Value | None) -> str | None:
    return value if isinstance(value, str) else None


def _atom_name(value: Value | None) -> str | None:
    return value.name if isinstance(value, Atom) else None


def _convert_exit(value: Value, room_id: str, consts: dict[str, Value]) -> Json:
    value = _resolve(value, consts)
    if isinstance(value, Form) and value.head == "SETG" and len(value.items) == 3:
        return _convert_exit(value.items[2], room_id, consts)  # <SETG NAME exit> evaluates to exit
    if isinstance(value, str):
        return {"type": "room", "to": value}
    if isinstance(value, Tagged) and value.tag == "NEXIT":
        blocked = value.value
        while isinstance(blocked, Tagged) and blocked.tag == "NEXIT":
            blocked = blocked.value  # the source has one doubled "#NEXIT #NEXIT"
        if isinstance(blocked, str):
            return {"type": "blocked", "message": blocked}
    if isinstance(value, Form) and value.head == "CEXIT":
        args = value.items[1:]
        if len(args) < 2 or not isinstance(args[0], str) or not isinstance(args[1], str):
            raise IngestError(f"malformed CEXIT in {room_id}: {value!r}")
        message = _optional_text(_resolve(args[2], consts)) if len(args) > 2 else None
        return {
            "type": "conditional",
            "flag": args[0],
            "to": args[1],
            "message": message,
            "flag_initial": len(args) > 3 and args[3] == Atom("T"),
            "action": _atom_name(args[4]) if len(args) > 4 else None,
        }
    if isinstance(value, Form) and value.head == "DOOR":
        args = value.items[1:]
        if len(args) < 3 or not all(isinstance(a, str) for a in args[:3]):
            raise IngestError(f"malformed DOOR in {room_id}: {value!r}")
        door, room1, room2 = (str(a) for a in args[:3])
        if room_id not in (room1, room2):
            raise IngestError(f"DOOR {door} does not touch {room_id}")
        message = _optional_text(_resolve(args[3], consts)) if len(args) > 3 else None
        return {
            "type": "door",
            "door": door,
            "to": room2 if room_id == room1 else room1,
            "message": message,
            "action": _atom_name(args[4]) if len(args) > 4 else None,
        }
    raise IngestError(f"unrecognised exit in {room_id}: {value!r}")


def _convert_exits(value: Value, room_id: str, consts: dict[str, Value]) -> dict[str, Json]:
    value = _resolve(value, consts)
    if not (isinstance(value, Form) and value.head == "EXIT"):
        raise IngestError(f"{room_id}: expected an <EXIT ...> form, got {value!r}")
    items = list(value.items[1:])
    if items == ["#!#!#", "!"]:  # NULEXIT: a room with no exits
        return {}
    if len(items) % 2:
        raise IngestError(f"{room_id}: odd number of EXIT items")
    exits: dict[str, Json] = {}
    for direction, target in zip(items[::2], items[1::2], strict=True):
        if not isinstance(direction, str):
            raise IngestError(f"{room_id}: bad direction {direction!r}")
        exits[direction.lower()] = _convert_exit(target, room_id, consts)
    return exits


def _object_ids(value: Value, room_id: str) -> list[str]:
    if not isinstance(value, Seq):
        raise IngestError(f"{room_id}: expected an object list, got {value!r}")
    ids: list[str] = []
    for item in value.items:
        if not (
            isinstance(item, Form) and item.head == "GET-OBJ" and isinstance(item.items[1], str)
        ):
            raise IngestError(f"{room_id}: unrecognised object reference {item!r}")
        ids.append(item.items[1])
    return ids


def _convert_props(value: Value, room_id: str, consts: dict[str, Value]) -> Json:
    if not isinstance(value, Seq) or len(value.items) % 2:
        raise IngestError(f"{room_id}: malformed room properties {value!r}")
    props: Json = {}
    for key, val in zip(value.items[::2], value.items[1::2], strict=True):
        if not isinstance(key, Atom):
            raise IngestError(f"{room_id}: bad property key {key!r}")
        if key.name == "RGLOBAL":
            props["global_bits"] = _bit_names(val, consts)
        elif key.name == "RVAL":
            if not isinstance(val, int):
                raise IngestError(f"{room_id}: RVAL must be a number")
            props["value"] = val
        else:
            raise IngestError(f"{room_id}: unknown room property {key.name}")
    return props


def convert_room(form: Form, consts: dict[str, Value]) -> Json:
    args = form.items[1:]
    if len(args) < 4 or not isinstance(args[0], str):
        raise IngestError(f"malformed ROOM: {form!r}")
    room_id = args[0]
    description = _text(args[1], consts, f"{room_id} description")
    flags = _bit_names(args[6], consts) if len(args) > 6 else []
    props = _convert_props(args[7], room_id, consts) if len(args) > 7 else {}
    return {
        "id": room_id,
        "name": _text(args[2], consts, f"{room_id} name"),
        "description": description or None,
        "exits": _convert_exits(args[3], room_id, consts),
        "objects": _object_ids(args[4], room_id) if len(args) > 4 else [],
        "action": _atom_name(args[5]) if len(args) > 5 else None,
        "flags": flags,
        "global_bits": props.get("global_bits", []),
        "value": props.get("value", 0),
    }


def check_references(rooms: list[Json]) -> None:
    ids = {r["id"] for r in rooms}
    if len(ids) != len(rooms):
        raise IngestError("duplicate room ids")
    for room in rooms:
        for direction, ex in room["exits"].items():
            if "to" in ex and ex["to"] not in ids:
                raise IngestError(f"{room['id']} {direction}: unknown room {ex['to']}")


def extract_rooms(text: str) -> list[Json]:
    """Walk the file in order: a constant may be redefined, so each room sees the latest value."""
    consts: dict[str, Value] = {}
    rooms: list[Json] = []
    for form in read_all(text):
        if (definition := _constant_definition(form)) is not None:
            consts[definition[0]] = definition[1]
        elif isinstance(form, Form) and form.head == "ROOM":
            rooms.append(convert_room(form, consts))
    check_references(rooms)
    return rooms


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    ap.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = ap.parse_args(argv)

    rooms = extract_rooms(args.source.read_text(encoding="utf-8"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {"source": f"{args.source.parent.name}/{args.source.name}", "rooms": rooms}
    args.output.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(rooms)} rooms to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
