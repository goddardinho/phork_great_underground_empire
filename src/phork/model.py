"""World data (immutable, loaded from world.json) and game state (mutable, serialisable).

Holders are strings: `R:<room id>` for a room, `O:<object id>` for a container, and
`PLAYER` for the player's inventory. Each holder has an ordered list of object ids.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PLAYER = "PLAYER"


def room_holder(room_id: str) -> str:
    return f"R:{room_id}"


def object_holder(object_id: str) -> str:
    return f"O:{object_id}"


@dataclass(frozen=True)
class Exit:
    """One way out of a room.

    kind is one of: room (plain), blocked (message only), conditional (guarded by a global
    flag and/or an action), door (passable while its door object is open).
    """

    kind: str
    to: str | None = None
    message: str | None = None
    flag: str | None = None
    door: str | None = None
    action: str | None = None


@dataclass(frozen=True)
class Room:
    id: str
    name: str
    description: str | None
    exits: dict[str, Exit]
    flags: frozenset[str]
    global_bits: frozenset[str]
    value: int
    action: str | None


@dataclass(frozen=True)
class GameObject:
    id: str
    names: frozenset[str]
    adjectives: frozenset[str]
    name: str
    flags: frozenset[str]
    action: str | None
    props: dict[str, Any]
    scope: str
    global_bit: str | None


@dataclass(frozen=True)
class Vocabulary:
    verbs: dict[str, str]
    verb_strings: dict[str, str]
    directions: dict[str, str]
    prepositions: dict[str, str]
    buzz: frozenset[str]


@dataclass(frozen=True)
class World:
    start: str
    globals: dict[str, bool]
    rooms: dict[str, Room]
    objects: dict[str, GameObject]
    contents: dict[str, tuple[str, ...]]
    strings: dict[str, str | list[str]]
    vocabulary: Vocabulary


@dataclass
class State:
    """Everything that changes during play, and nothing else. Save files serialise this."""

    location: str
    contents: dict[str, list[str]]
    object_flags: dict[str, set[str]]
    globals: dict[str, bool]
    seen_rooms: set[str] = field(default_factory=set)
    claimed: set[str] = field(default_factory=set)
    moves: int = 0
    score: int = 0
    raw_score: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "location": self.location,
            "contents": self.contents,
            "object_flags": {k: sorted(v) for k, v in self.object_flags.items()},
            "globals": self.globals,
            "seen_rooms": sorted(self.seen_rooms),
            "claimed": sorted(self.claimed),
            "moves": self.moves,
            "score": self.score,
            "raw_score": self.raw_score,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> State:
        return cls(
            location=data["location"],
            contents={k: list(v) for k, v in data["contents"].items()},
            object_flags={k: set(v) for k, v in data["object_flags"].items()},
            globals=dict(data["globals"]),
            seen_rooms=set(data["seen_rooms"]),
            claimed=set(data["claimed"]),
            moves=data["moves"],
            score=data["score"],
            raw_score=data["raw_score"],
        )

    @classmethod
    def initial(cls, world: World) -> State:
        return cls(
            location=world.start,
            contents={holder: list(ids) for holder, ids in world.contents.items()},
            object_flags={o.id: set(o.flags) for o in world.objects.values()},
            globals=dict(world.globals),
        )


def _exit_from_dict(raw: dict[str, Any]) -> Exit:
    return Exit(
        kind=raw["type"],
        to=raw.get("to"),
        message=raw.get("message"),
        flag=raw.get("flag"),
        door=raw.get("door"),
        action=raw.get("action"),
    )


def world_from_dict(raw: dict[str, Any]) -> World:
    rooms = {
        r["id"]: Room(
            id=r["id"],
            name=r["name"],
            description=r["description"],
            exits={d: _exit_from_dict(e) for d, e in r["exits"].items()},
            flags=frozenset(r["flags"]),
            global_bits=frozenset(r["global_bits"]),
            value=r["value"],
            action=r["action"],
        )
        for r in raw["rooms"]
    }
    objects = {
        o["id"]: GameObject(
            id=o["id"],
            names=frozenset(o["names"]),
            adjectives=frozenset(o["adjectives"]),
            name=o["name"],
            flags=frozenset(o["flags"]),
            action=o["action"],
            props=dict(o["props"]),
            scope=o["scope"],
            global_bit=o["global_bit"],
        )
        for o in raw["objects"]
    }
    vocab = raw["vocabulary"]
    return World(
        start=raw["start"],
        globals=dict(raw["globals"]),
        rooms=rooms,
        objects=objects,
        contents={holder: tuple(ids) for holder, ids in raw["contents"].items()},
        strings=dict(raw["strings"]),
        vocabulary=Vocabulary(
            verbs=dict(vocab["verbs"]),
            verb_strings=dict(vocab["verb_strings"]),
            directions=dict(vocab["directions"]),
            prepositions=dict(vocab["prepositions"]),
            buzz=frozenset(vocab["buzz"]),
        ),
    )


def load_world(path: Path) -> World:
    return world_from_dict(json.loads(path.read_text(encoding="utf-8")))
