"""Assemble `data/world.json`, the single file the engine loads, from the extracted data.

Run with: python -m phork.ingest.world

Rooms list their objects and containers list their contents. Here both become one table
of ordered `contents` keyed by holder (`R:<room>` or `O:<object>`), which is the
initial game state. Doors and windows that sit between two rooms appear in both rooms'
lists, exactly as in the source. The clock table (`clocks.py`) and the order of the source's
ROOMS list are added alongside.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from phork.ingest.clocks import extract_clocks
from phork.ingest.common import DATA_DIR, DEFAULT_SOURCE, IngestError, Json, constant_definition
from phork.ingest.mdl import Seq, read_all
from phork.ingest.melee import extract_melee
from phork.ingest.objects import extract_objects
from phork.ingest.rooms import extract_room_order, extract_rooms
from phork.ingest.vocabulary import extract_vocabulary

DEFAULT_OUTPUT = DATA_DIR / "world.json"

# <START "WHOUS" ...> in zork_mtl_source/rooms.mud
START_ROOM = "WHOUS"


def initial_globals(rooms: list[Json]) -> dict[str, bool]:
    """Initial value of every flag that guards a conditional exit.

    <CEXIT FLAG ROOM MSG INITIAL ACTION> sets FLAG to INITIAL when the exit is built.
    """
    values: dict[str, bool] = {}
    for room in rooms:
        for direction, ex in room["exits"].items():
            if ex["type"] != "conditional":
                continue
            flag, initial = ex["flag"], ex["flag_initial"]
            if values.setdefault(flag, initial) != initial:
                raise IngestError(
                    f"{room['id']} {direction}: {flag} has conflicting initial values"
                )
    return dict(sorted(values.items()))


def initial_contents(rooms: list[Json], objects: list[Json]) -> dict[str, list[str]]:
    contents: dict[str, list[str]] = {}
    for room in rooms:
        if room["objects"]:
            contents[f"R:{room['id']}"] = list(room["objects"])
    for obj in objects:
        if obj["contents"]:
            contents[f"O:{obj['id']}"] = list(obj["contents"])

    holders: dict[str, list[str]] = {}
    for holder, ids in contents.items():
        for object_id in ids:
            holders.setdefault(object_id, []).append(holder)
    for object_id, places in holders.items():
        in_objects = [p for p in places if p.startswith("O:")]
        if len(in_objects) > 1 or (in_objects and len(places) > 1):
            raise IngestError(f"{object_id} is in more than one place: {places}")
    return contents


def extract_strings(source: str) -> dict[str, str | list[str]]:
    """String constants (`<PSETG NAME "text">`, `<PSETG NAME '["a" "b"]>`) that routines print."""
    strings: dict[str, str | list[str]] = {}
    for form in read_all(source):
        if (definition := constant_definition(form)) is None:
            continue
        name, value = definition
        if isinstance(value, str):
            strings[name] = value
        elif (
            isinstance(value, Seq) and value.items and all(isinstance(v, str) for v in value.items)
        ):
            strings[name] = [str(v) for v in value.items]
    return dict(sorted(strings.items()))


def canonical_exits(exits: dict[str, Json], directions: dict[str, str]) -> dict[str, Json]:
    """Key exits by canonical direction: OUT and LEAVE are the same direction as EXIT.

    As in the source (the first matching entry wins), a repeated direction is ignored.
    """
    result: dict[str, Json] = {}
    for key, exit_ in exits.items():
        result.setdefault(directions.get(key.upper(), key.upper()), exit_)
    return result


def assemble(source: str, endgame: str = "") -> Json:
    rooms = extract_rooms(source)
    objects = extract_objects(source, rooms)
    if START_ROOM not in {r["id"] for r in rooms}:
        raise IngestError(f"unknown start room {START_ROOM}")
    room_order = extract_room_order(source)
    if sorted(room_order) != sorted(r["id"] for r in rooms):
        raise IngestError("the ROOMS list does not match the defined rooms")
    vocabulary = extract_vocabulary(source)
    return {
        "source": "zork_mtl_source/dung.mud",
        "start": START_ROOM,
        "strings": extract_strings(source),
        "globals": initial_globals(rooms),
        "rooms": [
            {
                **{k: v for k, v in r.items() if k != "objects"},
                "exits": canonical_exits(r["exits"], vocabulary["directions"]),
            }
            for r in rooms
        ],
        "objects": [{k: v for k, v in o.items() if k != "contents"} for o in objects],
        "contents": initial_contents(rooms, objects),
        "room_order": room_order,
        "clocks": extract_clocks(source + "\n" + endgame, objects),
        "melee": extract_melee(source),
        "vocabulary": vocabulary,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    ap.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = ap.parse_args(argv)

    endgame = args.source.with_name("act4.mud")
    world = assemble(
        args.source.read_text(encoding="utf-8"),
        endgame.read_text(encoding="utf-8") if endgame.exists() else "",
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(world, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"wrote {len(world['rooms'])} rooms, {len(world['objects'])} objects, "
        f"{len(world['globals'])} flags to {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
