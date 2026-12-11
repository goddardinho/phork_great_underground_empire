"""World data (immutable, loaded from JSON) and game state (mutable, serialisable)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PLAYER = "PLAYER"


@dataclass(frozen=True)
class Room:
    id: str
    name: str
    description: str
    exits: dict[str, str] = field(default_factory=dict)
    flags: frozenset[str] = frozenset()


@dataclass(frozen=True)
class GameObject:
    id: str
    name: str
    description: str
    synonyms: frozenset[str] = frozenset()
    flags: frozenset[str] = frozenset()
    location: str | None = None
    props: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class World:
    start: str
    rooms: dict[str, Room]
    objects: dict[str, GameObject]


@dataclass
class State:
    """Everything that changes during play, and nothing else. Save files serialise this."""

    location: str
    object_locations: dict[str, str | None]
    flags: set[str] = field(default_factory=set)
    moves: int = 0
    score: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "location": self.location,
            "object_locations": self.object_locations,
            "flags": sorted(self.flags),
            "moves": self.moves,
            "score": self.score,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> State:
        return cls(
            location=data["location"],
            object_locations=dict(data["object_locations"]),
            flags=set(data["flags"]),
            moves=data["moves"],
            score=data["score"],
        )

    @classmethod
    def initial(cls, world: World) -> State:
        return cls(
            location=world.start,
            object_locations={o.id: o.location for o in world.objects.values()},
        )


def load_world(path: Path) -> World:
    raw = json.loads(path.read_text(encoding="utf-8"))
    rooms = {
        r["id"]: Room(
            id=r["id"],
            name=r["name"],
            description=r["description"],
            exits=dict(r.get("exits", {})),
            flags=frozenset(r.get("flags", [])),
        )
        for r in raw["rooms"]
    }
    objects = {
        o["id"]: GameObject(
            id=o["id"],
            name=o["name"],
            description=o["description"],
            synonyms=frozenset(s.lower() for s in o.get("synonyms", [])),
            flags=frozenset(o.get("flags", [])),
            location=o.get("location"),
            props=dict(o.get("props", {})),
        )
        for o in raw["objects"]
    }
    return World(start=raw["start"], rooms=rooms, objects=objects)
