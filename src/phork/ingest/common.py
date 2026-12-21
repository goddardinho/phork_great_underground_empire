"""Helpers shared by the MDL extractors (rooms, objects)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from phork.ingest.mdl import Atom, Form, Gref, Value

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_SOURCE = REPO_ROOT / "zork_mtl_source" / "dung.mud"
ENDGAME_SOURCE = DEFAULT_SOURCE.with_name("act4.mud")  # where the end game adds its clock events
DATA_DIR = REPO_ROOT / "src" / "phork" / "data"

Json = dict[str, Any]


class IngestError(ValueError):
    pass


def constant_definition(form: Value) -> tuple[str, Value] | None:
    """<PSETG NAME value> / <SETG NAME value> -> (NAME, value)."""
    if (
        isinstance(form, Form)
        and form.head in {"PSETG", "SETG", "MSETG"}
        and len(form.items) == 3
        and isinstance(form.items[1], Atom)
    ):
        return form.items[1].name, form.items[2]
    return None


def resolve(value: Value, consts: dict[str, Value]) -> Value:
    seen: set[str] = set()
    while isinstance(value, Gref) and value.name in consts:
        if value.name in seen:
            raise IngestError(f"cyclic constant {value.name}")
        seen.add(value.name)
        value = consts[value.name]
    return value


def text(value: Value, consts: dict[str, Value], what: str) -> str:
    value = resolve(value, consts)
    if not isinstance(value, str):
        raise IngestError(f"{what}: expected a string, got {value!r}")
    return value


def bit_names(value: Value, consts: dict[str, Value]) -> list[str]:
    """`,BIT`, `<+ ,BIT1 ,BIT2>`, `<>` or `0` -> list of bit names."""
    value = resolve(value, consts)
    if isinstance(value, Gref):
        return [value.name]
    if value == 0 or (isinstance(value, Form) and not value.items):
        return []
    if isinstance(value, Form) and value.head == "+":
        names: list[str] = []
        for item in value.items[1:]:
            names.extend(bit_names(item, consts))
        return names
    raise IngestError(f"unrecognised bit expression {value!r}")


def optional_text(value: Value | None) -> str | None:
    return value if isinstance(value, str) else None


def atom_name(value: Value | None) -> str | None:
    return value.name if isinstance(value, Atom) else None
