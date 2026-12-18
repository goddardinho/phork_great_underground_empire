"""Extract ROOM definitions from dung.mud. `python -m phork.ingest.world` writes the result."""

from __future__ import annotations

from collections.abc import Iterator

from phork.ingest.common import (
    IngestError,
    Json,
    atom_name,
    bit_names,
    constant_definition,
    optional_text,
    resolve,
    text,
)
from phork.ingest.mdl import Atom, Form, Seq, Tagged, Value, read_all


def _convert_exit(value: Value, room_id: str, consts: dict[str, Value]) -> Json:
    value = resolve(value, consts)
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
        message = optional_text(resolve(args[2], consts)) if len(args) > 2 else None
        return {
            "type": "conditional",
            "flag": args[0],
            "to": args[1],
            "message": message,
            "flag_initial": len(args) > 3 and args[3] == Atom("T"),
            "action": atom_name(args[4]) if len(args) > 4 else None,
        }
    if isinstance(value, Form) and value.head == "DOOR":
        args = value.items[1:]
        if len(args) < 3 or not all(isinstance(a, str) for a in args[:3]):
            raise IngestError(f"malformed DOOR in {room_id}: {value!r}")
        door, room1, room2 = (str(a) for a in args[:3])
        if room_id not in (room1, room2):
            raise IngestError(f"DOOR {door} does not touch {room_id}")
        message = optional_text(resolve(args[3], consts)) if len(args) > 3 else None
        return {
            "type": "door",
            "door": door,
            "to": room2 if room_id == room1 else room1,
            "message": message,
            "action": atom_name(args[4]) if len(args) > 4 else None,
        }
    raise IngestError(f"unrecognised exit in {room_id}: {value!r}")


def _convert_exits(value: Value, room_id: str, consts: dict[str, Value]) -> dict[str, Json]:
    value = resolve(value, consts)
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
            props["global_bits"] = bit_names(val, consts)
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
    description = text(args[1], consts, f"{room_id} description")
    # <DEFINE ROOM ... (BIT ,RLANDBIT) ...>: a room that names no bits is a land room
    flags = bit_names(args[6], consts) if len(args) > 6 else ["RLANDBIT"]
    props = _convert_props(args[7], room_id, consts) if len(args) > 7 else {}
    return {
        "id": room_id,
        "name": text(args[2], consts, f"{room_id} name"),
        "description": description or None,
        "exits": _convert_exits(args[3], room_id, consts),
        "objects": _object_ids(args[4], room_id) if len(args) > 4 else [],
        "action": atom_name(args[5]) if len(args) > 5 else None,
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


def share_doors(room: Json, doors: dict[tuple[str, frozenset[str]], Json]) -> None:
    """A door between two rooms is one DOOR structure: when the second room names it again, the
    constructor finds the first (FIND-DOOR) and its message and routine win."""
    for exit_ in room["exits"].values():
        if exit_["type"] != "door":
            continue
        key = (exit_["door"], frozenset({room["id"], exit_["to"]}))
        first = doors.setdefault(key, {"message": exit_["message"], "action": exit_["action"]})
        exit_["message"], exit_["action"] = first["message"], first["action"]


def extract_rooms(text: str) -> list[Json]:
    """Walk the file in order: a constant may be redefined, so each room sees the latest value."""
    consts: dict[str, Value] = {}
    rooms: list[Json] = []
    doors: dict[tuple[str, frozenset[str]], Json] = {}
    for form in read_all(text):
        if (definition := constant_definition(form)) is not None:
            consts[definition[0]] = definition[1]
        elif isinstance(form, Form) and form.head == "ROOM":
            room = convert_room(form, consts)
            share_doors(room, doors)
            rooms.append(room)
    check_references(rooms)
    return rooms


# Forms whose bodies are code that does not run while the file loads.
CODE_FORMS = {"DEFINE", "DEFMAC", "FUNCTION"}


def _created_rooms(value: Value) -> Iterator[str]:
    """Room ids in the order loading dung.mud first mentions them.

    GET-ROOM makes a room the first time its id is seen, and the EXIT, CEXIT and DOOR
    constructors call it for their destinations while ROOM's arguments are evaluated, so a
    room's exits are created before the room itself.
    """
    if isinstance(value, Seq):
        for item in value.items:
            yield from _created_rooms(item)
    elif isinstance(value, Tagged):
        yield from _created_rooms(value.value)
    elif isinstance(value, Form) and value.head not in CODE_FORMS:
        args = value.items[1:]
        if value.head == "GET-ROOM" and args and isinstance(args[0], str):
            yield args[0]
        elif value.head == "EXIT":
            if args[:1] == ("#!#!#",):  # NULEXIT, a room with no exits
                return
            for target in args[1::2]:
                if isinstance(target, str):
                    yield target
                else:
                    yield from _created_rooms(target)
        elif value.head in {"CEXIT", "DOOR"}:
            rooms = args[1:2] if value.head == "CEXIT" else args[1:3]
            yield from (r for r in rooms if isinstance(r, str))
        else:
            for item in args:
                yield from _created_rooms(item)
            if value.head == "ROOM" and isinstance(args[0], str):
                yield args[0]


def extract_room_order(text: str) -> list[str]:
    """The order of the source's ROOMS list, which JIGS-UP walks to scatter a dead player's
    belongings: every new room is added at the front, so it is newest first."""
    created: list[str] = []
    for form in read_all(text):
        for room_id in _created_rooms(form):
            if room_id not in created:
                created.append(room_id)
    return created[::-1]
