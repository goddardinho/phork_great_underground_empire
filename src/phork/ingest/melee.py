"""Extract the fight tables from dung.mud: what each weapon and villain says when it hits or
misses (`*-MELEE`), the table of outcomes by relative strength (`DEF1-RES`, ...), the list of
villains and each villain's best weapon.

`python -m phork.ingest.world` writes the result under `melee`.

A remark is a list of parts: text, or the atom D (the defender), A (the attacker) or W (the
weapon) which melee.mud's PRES fills in. They are written as plain strings and `{"var": "D"}`.
"""

from __future__ import annotations

from phork.ingest.common import IngestError, Json
from phork.ingest.mdl import Atom, Form, Gref, Seq, Value, read_all

PLACEHOLDERS = {"A", "D", "W"}
RESULT_TABLES = ("DEF1-RES", "DEF2-RES", "DEF3-RES")


def _remarks(name: str, value: Value) -> list[list[list[object]]]:
    """<PSETG X-MELEE '![ group ... !]>: the groups are indexed by outcome, each group lists the
    alternatives, each alternative is a list of parts."""
    if not isinstance(value, Seq):
        raise IngestError(f"{name}: expected a vector of groups, got {value!r}")
    groups: list[list[list[object]]] = []
    for group in value.items:
        if not isinstance(group, Seq):
            raise IngestError(f"{name}: bad group {group!r}")
        remarks: list[list[object]] = []
        for remark in group.items:
            if not isinstance(remark, Seq):
                raise IngestError(f"{name}: bad remark {remark!r}")
            parts: list[object] = []
            for part in remark.items:
                if isinstance(part, str):
                    parts.append(part)
                elif isinstance(part, Atom) and part.name in PLACEHOLDERS:
                    parts.append({"var": part.name})
                else:
                    raise IngestError(f"{name}: unknown part {part!r}")
            remarks.append(parts)
        groups.append(remarks)
    return groups


def _uvector(value: Value, bases: dict[str, list[str]], name: str) -> list[str] | list[list[str]]:
    """A `<UVECTOR ,MISSED ...>` of outcomes, or a `<UVECTOR ,DEF1 <REST ,DEF1> ...>` of such
    tables where `<REST x n>` drops the first n entries."""
    if not (isinstance(value, Form) and value.head == "UVECTOR"):
        raise IngestError(f"{name}: expected a <UVECTOR ...>, got {value!r}")
    items = value.items[1:]
    if all(isinstance(i, Gref) and i.name not in bases for i in items):
        return [i.name for i in items if isinstance(i, Gref)]
    rows: list[list[str]] = []
    for item in items:
        if isinstance(item, Gref) and item.name in bases:
            rows.append(list(bases[item.name]))
        elif isinstance(item, Form) and item.head == "REST" and isinstance(item.items[1], Gref):
            drop = item.items[2] if len(item.items) > 2 else 1
            if not isinstance(drop, int):
                raise IngestError(f"{name}: bad REST count in {item!r}")
            rows.append(list(bases[item.items[1].name][drop:]))
        else:
            raise IngestError(f"{name}: unrecognised table row {item!r}")
    return rows


def _object_ids(value: Value, name: str) -> list[str]:
    if not isinstance(value, Seq):
        raise IngestError(f"{name}: expected a list")
    ids: list[str] = []
    for item in value.items:
        if isinstance(item, Form) and item.head == "GET-OBJ" and isinstance(item.items[1], str):
            ids.append(item.items[1])
        else:
            ids.append("")  # a weapon strength: kept in place so triples stay aligned
    return ids


def extract_melee(source: str) -> Json:
    messages: dict[str, list[list[list[object]]]] = {}
    bases: dict[str, list[str]] = {}
    results: dict[str, list[list[str]]] = {}
    villains: list[str] = []
    best_weapons: list[list[object]] = []
    for form in read_all(source):
        if not (
            isinstance(form, Form)
            and form.head in {"PSETG", "SETG"}
            and len(form.items) == 3
            and isinstance(form.items[1], Atom)
        ):
            continue
        name, value = form.items[1].name, form.items[2]
        if name.endswith("-MELEE"):
            messages[name] = _remarks(name, value)
        elif name in RESULT_TABLES:
            results[name] = [list(r) for r in _uvector(value, bases, name)]
        elif name.startswith("DEF") and isinstance(value, Form) and value.head == "UVECTOR":
            bases[name] = [str(r) for r in _uvector(value, bases, name)]
        elif name == "VILLAINS":
            villains = _object_ids(value, name)
        elif name == "BEST-WEAPONS" and isinstance(value, Seq):
            triples = list(zip(value.items[::3], value.items[1::3], value.items[2::3], strict=True))
            for villain, weapon, reduction in triples:
                ids = _object_ids(Seq((villain, weapon)), name)
                best_weapons.append([ids[0], ids[1], reduction])
    if sorted(results) != sorted(RESULT_TABLES) or not villains or not best_weapons:
        raise IngestError("the fight tables of dung.mud were not all found")
    return {
        "villains": villains,
        "best_weapons": best_weapons,
        "results": results,
        "messages": messages,
    }
