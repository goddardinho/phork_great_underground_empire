"""Extract OBJECT and GOBJECT definitions from dung.mud into `data/objects.json`.

Run with: python -m phork.ingest.objects

Objects are keyed by their first name (the 5-letter id used by <GET-OBJ "ID">). As in the
original, a later definition of the same id replaces the earlier one. Where objects start
(in a room or inside another object) is not stored here: rooms list their objects
(`rooms.json`) and containers list their contents (`contents`).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from phork.ingest.common import (
    DATA_DIR,
    DEFAULT_SOURCE,
    IngestError,
    Json,
    atom_name,
    bit_names,
    constant_definition,
    resolve,
    text,
)
from phork.ingest.mdl import Atom, Form, Gref, Seq, Tagged, Value, read_all
from phork.ingest.rooms import extract_rooms

DEFAULT_OUTPUT = DATA_DIR / "objects.json"

# Containers of object definitions that are not plain top-level OBJECT/GOBJECT forms.
WRAPPERS = {"SETG", "PUT"}


def _to_json(value: Value, consts: dict[str, Value]) -> object:
    """Lossless conversion of a property value; code and unresolved globals stay symbolic."""
    value = resolve(value, consts)
    if isinstance(value, (str, int)):
        return value
    if isinstance(value, Gref):
        return {"ref": value.name}
    if isinstance(value, Atom):
        return {"atom": value.name}
    if isinstance(value, Seq):
        return [_to_json(v, consts) for v in value.items]
    if isinstance(value, Tagged):
        return {"tag": value.tag, "value": _to_json(value.value, consts)}
    if not value.items:
        return None  # <> is MDL's false
    return {"call": value.head, "args": [_to_json(v, consts) for v in value.items[1:]]}


def _strings(value: Value, what: str) -> list[str]:
    if not isinstance(value, Seq) or not all(isinstance(v, str) for v in value.items):
        raise IngestError(f"{what}: expected a list of strings, got {value!r}")
    return [str(v) for v in value.items]


def _contents(value: Value, object_id: str) -> list[str]:
    if not isinstance(value, Seq):
        raise IngestError(f"{object_id}: expected a contents list, got {value!r}")
    ids: list[str] = []
    for item in value.items:
        if not (
            isinstance(item, Form) and item.head == "GET-OBJ" and isinstance(item.items[1], str)
        ):
            raise IngestError(f"{object_id}: unrecognised contents entry {item!r}")
        ids.append(item.items[1])
    return ids


def _props(value: Value, object_id: str, consts: dict[str, Value]) -> Json:
    if not isinstance(value, Seq) or len(value.items) % 2:
        raise IngestError(f"{object_id}: malformed properties {value!r}")
    props: Json = {}
    for key, val in zip(value.items[::2], value.items[1::2], strict=True):
        if not isinstance(key, Atom):
            raise IngestError(f"{object_id}: bad property key {key!r}")
        if key.name != "OGLOBAL":  # the global bit is recorded as `global_bit` instead
            props[key.name] = _to_json(val, consts)
    return props


def convert_object(form: Form, consts: dict[str, Value]) -> Json:
    is_global = form.head == "GOBJECT"
    args = list(form.items[1:])
    global_bit: str | None = None
    if is_global:
        if not args:
            raise IngestError(f"malformed GOBJECT: {form!r}")
        global_bit = atom_name(args.pop(0))
    if len(args) < 4:
        raise IngestError(f"malformed {form.head}: {form!r}")
    names = _strings(args[0], "names")
    if not names:
        raise IngestError(f"{form.head} without a name: {form!r}")
    object_id = names[0]
    return {
        "id": object_id,
        "scope": "global" if is_global else "local",
        "global_bit": global_bit,
        "names": names,
        "adjectives": _strings(args[1], f"{object_id} adjectives"),
        "name": text(args[2], consts, f"{object_id} name"),
        "flags": bit_names(args[3], consts),
        "action": atom_name(args[4]) if len(args) > 4 else None,
        "contents": _contents(args[5], object_id) if len(args) > 5 else [],
        "props": _props(args[6], object_id, consts) if len(args) > 6 else {},
        "redefined": False,
    }


def _object_forms(form: Value) -> list[Form]:
    """OBJECT/GOBJECT forms at the top level or directly inside a SETG/PUT wrapper."""
    if not isinstance(form, Form):
        return []
    if form.head in {"OBJECT", "GOBJECT"}:
        return [form]
    if form.head in WRAPPERS:
        return [f for item in form.items for f in _object_forms(item)]
    return []


def check_references(objects: list[Json], rooms: list[Json]) -> None:
    ids = {o["id"] for o in objects}
    missing: list[str] = []
    for obj in objects:
        missing += [f"{obj['id']} contains {c}" for c in obj["contents"] if c not in ids]
    for room in rooms:
        missing += [f"{room['id']} lists {o}" for o in room["objects"] if o not in ids]
    if missing:
        raise IngestError("references to undefined objects: " + "; ".join(missing))


def extract_objects(source: str, rooms: list[Json] | None = None) -> list[Json]:
    """Walk the file in order so each object sees the constants defined before it."""
    consts: dict[str, Value] = {}
    objects: dict[str, Json] = {}
    for form in read_all(source):
        if (definition := constant_definition(form)) is not None:
            consts[definition[0]] = definition[1]
        for obj_form in _object_forms(form):
            obj = convert_object(obj_form, consts)
            obj["redefined"] = obj["id"] in objects
            objects[obj["id"]] = obj
    result = list(objects.values())
    check_references(result, rooms if rooms is not None else extract_rooms(source))
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    ap.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = ap.parse_args(argv)

    objects = extract_objects(args.source.read_text(encoding="utf-8"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {"source": f"{args.source.parent.name}/{args.source.name}", "objects": objects}
    args.output.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(objects)} objects to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
