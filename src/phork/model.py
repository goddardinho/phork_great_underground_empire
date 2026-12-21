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


# CPUVEC in dung.mud: the Chinese puzzle, 8 cells to a row. 0 is no wall, 1 a fixed wall, -1 a
# movable wall, -2 the ladder that works and -3 the one that does not.
CP_GRID = (
    (1, 1, 1, 1, 1, 1, 1, 1)
    + (1, 0, -1, 0, 0, -1, 0, 1)
    + (1, -1, 0, 1, 0, -2, 0, 1)
    + (1, 0, 0, 0, 0, 1, 0, 1)
    + (1, -3, 0, 0, -1, -1, 0, 1)
    + (1, 0, 0, -1, 0, 0, 0, 1)
    + (1, 1, 1, 0, 0, 0, 1, 1)
    + (1, 1, 1, 1, 1, 1, 1, 1)
)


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
class Varg:
    """One object slot of a syntax (VARG in the source).

    `bits` are the flags an object must have (None: any flag at all, empty: no object at all);
    `fwim` the flags that guess a missing object; `hand`, `room`, `reach`, `try_take` and
    `have` are the VABIT, VRBIT, VFBIT, VTBIT and VCBIT flags of the VWORD slot.
    """

    prep: str | None
    bits: frozenset[str] | None
    fwim: frozenset[str] | None
    hand: bool
    room: bool
    reach: bool
    try_take: bool
    have: bool


@dataclass(frozen=True)
class Syntax:
    verb: str
    driver: bool
    flip: bool
    direct: Varg
    indirect: Varg


@dataclass(frozen=True)
class Word:
    """An entry of WORDS-POBL: a preposition ("prep"), an adjective ("adj"), a buzz word
    ("buzz") or a verb id ("verb"). `id` is the canonical word, so synonyms compare equal."""

    type: str
    id: str


@dataclass(frozen=True)
class Vocabulary:
    verbs: dict[str, str]  # typed verb word -> action name
    verb_strings: dict[str, str]  # action name -> the name used in questions ("Attack")
    directions: dict[str, str]
    words: dict[str, Word]
    objects: dict[str, str]  # object name -> id of the first object that has it
    syntax: dict[str, tuple[Syntax, ...]]  # action name -> its syntaxes, in order


@dataclass(frozen=True)
class ClockEvent:
    """A <CEVENT tick action flag id death>: its initial tick and flag, and the routine that
    runs (with the verb C-INT) when the tick reaches zero."""

    id: str
    action: str
    tick: int
    enabled: bool
    death: bool


@dataclass(frozen=True)
class Placeholder:
    """A word in a fight remark that melee.mud's PRES fills in: A (attacker), D (defender) or
    W (the defender's weapon)."""

    name: str


@dataclass(frozen=True)
class Melee:
    """The fight tables of dung.mud (see ingest/melee.py)."""

    villains: tuple[str, ...]
    best_weapons: tuple[tuple[str, str, int], ...]  # (villain, weapon, strength it takes off)
    results: dict[str, tuple[tuple[str, ...], ...]]  # DEF1-RES, ...: outcome names by roll
    messages: dict[str, tuple[tuple[tuple[str | Placeholder, ...], ...], ...]]  # by outcome


@dataclass(frozen=True)
class World:
    start: str
    globals: dict[str, bool]
    rooms: dict[str, Room]
    objects: dict[str, GameObject]
    contents: dict[str, tuple[str, ...]]
    strings: dict[str, str | list[str]]
    vocabulary: Vocabulary
    clocks: dict[str, ClockEvent]
    clock_order: tuple[str, ...]  # events registered at the start, in the order the demon runs them
    room_order: tuple[str, ...]  # the source's ROOMS list, newest room first
    melee: Melee


@dataclass(frozen=True)
class Phrase:
    """A prepositional phrase in a parse: `in the case`."""

    prep: str
    obj: str


Slot = str | Phrase | None  # an object id, a phrase, or nothing


@dataclass
class Orphan:
    """ORPHANS: the half-understood command the next input may complete ("Take what?")."""

    flag: bool = False
    verb: str | None = None  # an action name
    slot1: Slot = None
    prep: str | None = None
    name: str | None = None  # the ambiguous noun, as typed
    slot2: Slot = None


@dataclass
class Clock:
    """The changing part of a clock event: CTICK and CFLAG."""

    tick: int
    enabled: bool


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
    spell: str | None = None  # SPELL!-FLAG: the word of the incantation that was used
    eg_score: int = 0  # EG-SCORE: the score of the end game, which counts apart from the rest
    clocks: dict[str, Clock] = field(default_factory=dict)
    clock_order: list[str] = field(default_factory=list)  # registered events, demon order
    light_counts: dict[str, int] = field(default_factory=dict)  # OLINT counter per object
    deaths: int = 0
    player_action: str | None = None  # the player's AACTION: DEAD-FUNCTION while dead
    vehicle: str | None = None  # AVEHICLE: the vehicle the player is in
    strength: int = 0  # ASTRENGTH: how wounded the player is (zero or less)
    staggered: bool = False  # ASTAGGERED: the player lost the next blow
    ostrength: dict[str, int] = field(default_factory=dict)  # OSTRENGTH of the villains
    villain_probs: dict[str, int] = field(default_factory=dict)  # VILLAIN-PROBS
    omatch: dict[str, int] = field(default_factory=dict)  # OMATCH: matches left in a book
    room_flags: dict[str, set[str]] = field(default_factory=dict)  # RBITS, which puzzles change
    door_strings: dict[str, str] = field(default_factory=dict)  # DSTR of a door, by door@rooms
    otval: dict[str, int] = field(default_factory=dict)  # treasure values a puzzle has changed
    odesc1: dict[str, str] = field(default_factory=dict)  # ODESC1 of objects a puzzle has changed
    osize: dict[str, int] = field(default_factory=dict)  # OSIZE the tea room's cakes changed
    bloc: str = "VLBOT"  # BLOC: the room the balloon is in
    binf: str | None = None  # BINF!-FLAG: the object burning in the balloon's receptacle
    btie: str | None = None  # BTIE!-FLAG: the hook the balloon is tied to
    timber_tie: str | None = None  # TIMBER-TIE!-FLAG: what the rope in the dome is tied to
    matobj: str | None = None  # MATOBJ: what lies on the mat in front of the palantir's door
    mdir: int = 270  # MDIR: which way the mirror box faces, in degrees (0 is north)
    mloc: str = "MRB"  # MLOC: the hallway the mirror box is over
    poleup: int = 0  # POLEUP!-FLAG: the short pole: in the hole (0), on the floor (1), raised (2)
    mr1: bool = True  # MR1!-FLAG: the mirror on one side of the box is whole
    mr2: bool = True  # MR2!-FLAG: so is the one on the other
    nqatt: int = 0  # NQATT: wrong answers given to the question being asked
    questions: list[int] = field(default_factory=list)  # NQVEC: the questions still to ask
    lcell: int = 1  # LCELL: the cell that is in the slot between the corridors
    pnumb: int = 1  # PNUMB: the number the dial points at
    cells: list[list[str]] = field(default_factory=lambda: [[] for _ in range(8)])  # CELLS
    fol_flag: bool = True  # FOLFLAG: the dungeon master was seen to follow
    cp_here: int = 10  # CPHERE: the cell of the Chinese puzzle you are in (1 to 64)
    cp_grid: list[int] = field(default_factory=lambda: list(CP_GRID))  # CPUVEC
    # CPOBJS: what lies in the cells you are not in (the room "CP" holds the cell you are in)
    cp_objs: dict[int, list[str]] = field(
        default_factory=lambda: {37: ["GCARD"], 52: ["CPSLT", "CPDOR"]}
    )
    scol_room: str | None = "BKVW"  # SCOL-ROOM: where the bank's curtain of light leads
    scol_active: str = "FCHMP"  # SCOL-ACTIVE: the room whose walls you can pass through
    counters: dict[str, int] = field(default_factory=dict)  # BEACH-DIG and GUANO-DIG
    sword_demon: bool = False  # the sword's demon is watching (it is switched on by taking it)
    thief_active: bool = True  # HACTION of the thief's demon: false while he is out or dead
    thief_bag: list[str] = field(default_factory=list)  # HOBJS: what is in his bag
    thief_room: str = ""  # HROOM: where the thief is, whether or not he can be seen
    thief_index: int = 0  # where HROOMS stands in the source's list of rooms
    thief_flag: bool = False  # HFLAG: he has already done his business in this room
    room_desc: dict[str, str] = field(default_factory=dict)  # RDESC1 of rooms a puzzle has wrecked
    munged_room: str = ""  # MUNGED-ROOM: the room the next explosion collapses
    odesc2: dict[str, str] = field(default_factory=dict)  # ODESC2 (the name) a puzzle has changed
    room_gbits: dict[str, set[str]] = field(default_factory=dict)  # RGLOBAL bits a puzzle added
    hellos: int = 0  # HS: how often the player has greeted the sailor
    played: float = 0.0  # seconds spent playing, for the TIME verb
    orphan: Orphan = field(default_factory=Orphan)
    last_it: str = "#####"  # what "it" refers to
    parse_cont: list[tuple[str, str]] | None = None  # the rest of a "THEN" command
    last_words: list[tuple[str, str]] = field(default_factory=list)  # for "again"
    unknown_words: tuple[list[tuple[str, str]], int] | None = None  # for "oops"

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
            "eg_score": self.eg_score,
            "spell": self.spell,
            "clocks": {k: {"tick": c.tick, "enabled": c.enabled} for k, c in self.clocks.items()},
            "clock_order": self.clock_order,
            "light_counts": self.light_counts,
            "deaths": self.deaths,
            "player_action": self.player_action,
            "vehicle": self.vehicle,
            "strength": self.strength,
            "staggered": self.staggered,
            "ostrength": self.ostrength,
            "villain_probs": self.villain_probs,
            "omatch": self.omatch,
            "room_flags": {k: sorted(v) for k, v in self.room_flags.items()},
            "door_strings": self.door_strings,
            "otval": self.otval,
            "odesc1": self.odesc1,
            "osize": self.osize,
            "bloc": self.bloc,
            "binf": self.binf,
            "btie": self.btie,
            "timber_tie": self.timber_tie,
            "matobj": self.matobj,
            "mdir": self.mdir,
            "mloc": self.mloc,
            "poleup": self.poleup,
            "mr1": self.mr1,
            "mr2": self.mr2,
            "nqatt": self.nqatt,
            "questions": self.questions,
            "lcell": self.lcell,
            "pnumb": self.pnumb,
            "cells": self.cells,
            "fol_flag": self.fol_flag,
            "cp_here": self.cp_here,
            "cp_grid": self.cp_grid,
            "cp_objs": {str(k): v for k, v in self.cp_objs.items()},
            "scol_room": self.scol_room,
            "scol_active": self.scol_active,
            "sword_demon": self.sword_demon,
            "room_desc": self.room_desc,
            "odesc2": self.odesc2,
            "room_gbits": {k: sorted(v) for k, v in self.room_gbits.items()},
            "munged_room": self.munged_room,
            "thief_active": self.thief_active,
            "thief_bag": self.thief_bag,
            "thief_room": self.thief_room,
            "thief_index": self.thief_index,
            "thief_flag": self.thief_flag,
            "counters": self.counters,
            "hellos": self.hellos,
            "played": self.played,
            "orphan": _orphan_to_dict(self.orphan),
            "last_it": self.last_it,
            "parse_cont": self.parse_cont,
            "last_words": self.last_words,
            "unknown_words": self.unknown_words,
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
            eg_score=data["eg_score"],
            spell=data["spell"],
            clocks={k: Clock(c["tick"], c["enabled"]) for k, c in data["clocks"].items()},
            clock_order=list(data["clock_order"]),
            light_counts=dict(data["light_counts"]),
            deaths=data["deaths"],
            player_action=data["player_action"],
            vehicle=data["vehicle"],
            strength=data["strength"],
            staggered=data["staggered"],
            ostrength=dict(data["ostrength"]),
            villain_probs=dict(data["villain_probs"]),
            omatch=dict(data["omatch"]),
            room_flags={k: set(v) for k, v in data["room_flags"].items()},
            door_strings=dict(data["door_strings"]),
            otval=dict(data["otval"]),
            odesc1=dict(data["odesc1"]),
            osize=dict(data.get("osize", {})),
            bloc=data["bloc"],
            binf=data["binf"],
            btie=data["btie"],
            timber_tie=data["timber_tie"],
            matobj=data["matobj"],
            mdir=data["mdir"],
            mloc=data["mloc"],
            poleup=data["poleup"],
            mr1=data["mr1"],
            mr2=data["mr2"],
            nqatt=data["nqatt"],
            questions=list(data["questions"]),
            lcell=data["lcell"],
            pnumb=data["pnumb"],
            cells=[list(c) for c in data["cells"]],
            fol_flag=data["fol_flag"],
            cp_here=data["cp_here"],
            cp_grid=list(data["cp_grid"]),
            cp_objs={int(k): list(v) for k, v in data["cp_objs"].items()},
            scol_room=data["scol_room"],
            scol_active=data["scol_active"],
            sword_demon=data["sword_demon"],
            room_desc=dict(data["room_desc"]),
            odesc2=dict(data["odesc2"]),
            room_gbits={k: set(v) for k, v in data["room_gbits"].items()},
            munged_room=data["munged_room"],
            thief_active=data["thief_active"],
            thief_bag=list(data["thief_bag"]),
            thief_room=data["thief_room"],
            thief_index=data["thief_index"],
            thief_flag=data["thief_flag"],
            counters=dict(data["counters"]),
            hellos=data["hellos"],
            played=data["played"],
            orphan=_orphan_from_dict(data["orphan"]),
            last_it=data["last_it"],
            parse_cont=[(w, t) for w, t in data["parse_cont"]] if data["parse_cont"] else None,
            last_words=[(w, t) for w, t in data["last_words"]],
            unknown_words=(
                ([(w, t) for w, t in data["unknown_words"][0]], data["unknown_words"][1])
                if data["unknown_words"]
                else None
            ),
        )

    @classmethod
    def initial(cls, world: World) -> State:
        return cls(
            location=world.start,
            thief_room=world.room_order[0],
            contents={holder: list(ids) for holder, ids in world.contents.items()},
            object_flags={o.id: set(o.flags) for o in world.objects.values()},
            globals=dict(world.globals),
            clocks={e.id: Clock(e.tick, e.enabled) for e in world.clocks.values()},
            clock_order=list(world.clock_order),
            light_counts={o.id: 0 for o in world.objects.values() if "OLINT" in o.props},
            ostrength={
                v: o.props["OSTRENGTH"]
                for v in world.melee.villains
                if isinstance((o := world.objects[v]).props.get("OSTRENGTH"), int)
            },
            villain_probs=dict.fromkeys(world.melee.villains, 0),
            room_flags={r.id: set(r.flags) for r in world.rooms.values()},
            omatch={
                o.id: o.props["OMATCH"]
                for o in world.objects.values()
                if isinstance(o.props.get("OMATCH"), int)
            },
        )


def _slot_to_dict(slot: Slot) -> Any:
    return {"prep": slot.prep, "obj": slot.obj} if isinstance(slot, Phrase) else slot


def _slot_from_dict(raw: Any) -> Slot:
    return Phrase(raw["prep"], raw["obj"]) if isinstance(raw, dict) else raw


def _orphan_to_dict(orphan: Orphan) -> dict[str, Any]:
    return {
        "flag": orphan.flag,
        "verb": orphan.verb,
        "slot1": _slot_to_dict(orphan.slot1),
        "prep": orphan.prep,
        "name": orphan.name,
        "slot2": _slot_to_dict(orphan.slot2),
    }


def _orphan_from_dict(raw: dict[str, Any]) -> Orphan:
    return Orphan(
        raw["flag"],
        raw["verb"],
        _slot_from_dict(raw["slot1"]),
        raw["prep"],
        raw["name"],
        _slot_from_dict(raw["slot2"]),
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


def _varg_from_dict(raw: dict[str, Any]) -> Varg:
    def bits(value: list[str] | None) -> frozenset[str] | None:
        return None if value is None else frozenset(value)

    return Varg(
        prep=raw["prep"],
        bits=bits(raw["bits"]),
        fwim=bits(raw["fwim"]),
        hand=raw["hand"],
        room=raw["room"],
        reach=raw["reach"],
        try_take=raw["try"],
        have=raw["have"],
    )


def _vocabulary_from_dict(raw: dict[str, Any]) -> Vocabulary:
    return Vocabulary(
        verbs=dict(raw["verbs"]),
        verb_strings=dict(raw["verb_strings"]),
        directions=dict(raw["directions"]),
        words={w: Word(e["type"], e["id"]) for w, e in raw["words"].items()},
        objects=dict(raw["objects"]),
        syntax={
            action: tuple(
                Syntax(
                    verb=s["verb"],
                    driver=s["driver"],
                    flip=s["flip"],
                    direct=_varg_from_dict(s["direct"]),
                    indirect=_varg_from_dict(s["indirect"]),
                )
                for s in syntaxes
            )
            for action, syntaxes in raw["syntax"].items()
        },
    )


def _melee_from_dict(raw: dict[str, Any]) -> Melee:
    def part(raw_part: Any) -> str | Placeholder:
        return Placeholder(raw_part["var"]) if isinstance(raw_part, dict) else raw_part

    return Melee(
        villains=tuple(raw["villains"]),
        best_weapons=tuple((v, w, n) for v, w, n in raw["best_weapons"]),
        results={k: tuple(tuple(row) for row in rows) for k, rows in raw["results"].items()},
        messages={
            name: tuple(
                tuple(tuple(part(p) for p in remark) for remark in group) for group in groups
            )
            for name, groups in raw["messages"].items()
        },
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
    vocab = _vocabulary_from_dict(raw["vocabulary"])
    return World(
        start=raw["start"],
        globals=dict(raw["globals"]),
        rooms=rooms,
        objects=objects,
        contents={holder: tuple(ids) for holder, ids in raw["contents"].items()},
        strings=dict(raw["strings"]),
        vocabulary=vocab,
        clocks={e["id"]: ClockEvent(**e) for e in raw["clocks"]["events"]},
        clock_order=tuple(raw["clocks"]["order"]),
        room_order=tuple(raw["room_order"]),
        melee=_melee_from_dict(raw["melee"]),
    )


def load_world(path: Path) -> World:
    return world_from_dict(json.loads(path.read_text(encoding="utf-8")))
