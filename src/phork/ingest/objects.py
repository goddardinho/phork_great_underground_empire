"""Extract OBJECT and GOBJECT definitions from dung.mud.

`python -m phork.ingest.world` writes the result.

Objects are keyed by their first name (the 5-letter id used by <GET-OBJ "ID">). As in the
original, a later definition of the same id replaces the earlier one. Where objects start
(in a room or inside another object) is not stored here: rooms list their objects and
containers list their contents (`contents`), and the world assembler merges both.
"""

from __future__ import annotations

from phork.ingest.common import (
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
        if key.name == "OFMSGS" and isinstance(val, Gref):
            props[key.name] = {"ref": val.name}  # the table is in `melee`; keep its name
        elif key.name != "OGLOBAL":  # the global bit is recorded as `global_bit` instead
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


def _change_flags(form: Value, objects: dict[str, Json], consts: dict[str, Value]) -> None:
    """A top-level <TRO <FIND-OBJ "ID"> ,BIT> or <TRZ ...> after the definitions sets or clears
    flags of an object (the Chinese puzzle's slit is opened that way)."""
    if not (isinstance(form, Form) and form.head in {"TRO", "TRZ"} and len(form.items) == 3):
        return
    target = form.items[1]
    if not (
        isinstance(target, Form)
        and target.head in {"FIND-OBJ", "GET-OBJ"}
        and len(target.items) == 2
        and isinstance(target.items[1], str)
    ):
        return
    if target.items[1] not in objects:
        raise IngestError(f"{form.head} of undefined object {target.items[1]}")
    flags: list[str] = objects[target.items[1]]["flags"]
    for name in bit_names(form.items[2], consts):
        if form.head == "TRO" and name not in flags:
            flags.append(name)
        elif form.head == "TRZ" and name in flags:
            flags.remove(name)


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
        _change_flags(form, objects, consts)
    result = list(objects.values())
    check_references(result, rooms if rooms is not None else extract_rooms(source))
    return result
