"""The game loop and the small object-model API that verbs and actions are written against.

Method names follow the original routines where there is one (insert, remove, take_object,
lit, score_obj, ...), so ported routines read like the MDL they come from.
"""

from __future__ import annotations

import datetime
import random
import time
from collections.abc import Callable

from phork.engine import registry
from phork.engine.actors import Slots, move_actor
from phork.engine.parser import Command, Parser, Token, lex, quoted_parts
from phork.engine.services import SCRIPT_FILE, EndOfInput, FileStore, MemoryStore, Reader
from phork.model import PLAYER, GameObject, Room, State, Syntax, World, object_holder, room_holder

BIGFIX = (2**35 - 1) // 2  # <SETG BIGFIX </ <CHTYPE <MIN> FIX> 2>> on a 36-bit machine
LIGHT_SHAFT_POINTS = 10  # <SETG SCORE-MAX <+ ,SCORE-MAX <SETG LIGHT-SHAFT 10>>> in act2.mud

# Defaults of the object property slots: <MAKE-SLOT NAME TYPE DEFAULT> in defs.mud.
SLOT_DEFAULTS: dict[str, object] = {
    "OTVAL": 0,
    "OFVAL": 0,
    "OSIZE": 5,
    "OCAPAC": 0,
    "ODESCO": None,
    "ODESC1": "",
    "OREAD": None,
    "OSTRENGTH": 0,
    "OVTYPE": 0,
    "OMATCH": 0,
}


class Game:
    def __init__(
        self,
        world: World,
        state: State | None = None,
        rng: random.Random | None = None,
        store: FileStore | None = None,
        reader: Reader | None = None,
        user: str = "USER",
        clock: Callable[[], float] = time.monotonic,
        now: Callable[[], datetime.datetime] = datetime.datetime.now,
    ) -> None:
        self.world = world
        self.store: FileStore = store or MemoryStore()
        self.reader = reader  # asks the player a question; without one every answer is "no"
        self.user = user  # XUNM, the name a script file is said to be written under
        self.clock = clock  # seconds, for the TIME verb
        self._mark = clock()
        self.now = now  # the date and time of day, for the version and for bug reports
        stamp = now()
        months = world.strings["MONTHS"]
        assert isinstance(months, list)
        # VERS, which the source builds when the dungeon is saved; here, when the game starts
        self.version = f"This Zork created {months[stamp.month - 1]} {stamp.day}, {stamp.year}."
        self.save_name = "SAVE"  # SAVNM: saves go to ZORK.<save_name>
        self.scripting = False  # SCRIPT-CHANNEL: input and output are copied to a file
        self.state = state or State.initial(world)
        self.rng = rng or random.Random()
        self.finished = False
        self.skip_demons = False  # BUGFLAG: a bug report was written, so no demon runs this turn
        self.restarted = False  # the game began again during this command: nothing else runs
        self.cmd: Command | None = None  # the current command: PRSA, PRSO and PRSI in the source
        self.parse_won = False  # PARSE-WON: the command parsed, which lets clocks run
        self.told = False  # TELL-FLAG: something was printed since the last input
        self.quoted: tuple[list[Token], list[Token]] = ([], [])  # the words LEX kept past a quote
        self.bunch: list[str] = []  # BUNCH: the objects of the current "x, y and z"
        self.bunch_verb: str | None = None  # OBVERB of *BUN*: the verb applied to each
        self.bunch_syn: Syntax | None = None  # BUNCH-SYN
        self.fromdir: str | None = None  # FROMDIR: the direction the player last arrived by
        self.winner: str | None = None  # WINNER: the actor being told what to do, or None
        self.parked: Slots | None = None  # the player's room, inventory... while an actor acts
        self._out: list[str] = []

    @property
    def player_room(self) -> str:
        """AROOM of the player, which is not the room being acted in while an actor acts."""
        return self.parked.location if self.parked is not None else self.state.location

    # ---- output -------------------------------------------------------------------------

    def tell(self, text: str, *, end: str = "\n") -> None:
        """TELL: `end` is "\\n" for POST-CRLF and "" for a call that continues the line."""
        self.told = True
        self._out.append(text + end)

    def flush(self) -> str:
        """The text printed so far, taken out of the output."""
        text = "".join(self._out)
        self._out = []
        return text

    def yes_no(self) -> bool:
        """YES/NO: put the question to the player. Only a first letter of T or Y is a yes. With
        no reader there is nobody to ask, which counts as no."""
        if self.reader is None:
            return False
        try:
            answer = self.reader(self.flush())
        except EndOfInput:
            return False
        return answer[:1] in ("T", "t", "Y", "y")

    def pick_one(self, name: str) -> str:
        """PICK-ONE from a named list of messages (YUKS, DUMMY, ...)."""
        messages = self.world.strings[name]
        assert isinstance(messages, list)
        return messages[self.rng.randrange(len(messages))]  # MOD RANDOM <LENGTH ...>

    @property
    def gwim_disabled(self) -> bool:
        """GWIM-DISABLE: set while the player is dead, so nothing is guessed or taken."""
        return self.flag("GWIM-DISABLE")

    @property
    def lucky(self) -> bool:
        """LUCKY!-FLAG: true until the mirror is broken (<SETG LUCKY!-FLAG T> in util.mud)."""
        return self.state.globals.get("LUCKY", True)

    def prob(self, good: int, bad: int | None = None) -> bool:
        """PROB: true with the given chance (the source's <=, so 0..percent inclusive);
        the second chance applies once the player is unlucky."""
        percent = good if self.lucky or bad is None else bad
        return self.rng.randrange(100) <= percent

    # ---- world access -------------------------------------------------------------------

    @property
    def room(self) -> Room:
        return self.world.rooms[self.state.location]

    def obj(self, object_id: str) -> GameObject:
        return self.world.objects[object_id]

    def name(self, object_id: str) -> str:
        """ODESC2: what the object is called in messages, which a puzzle can change."""
        return self.state.odesc2.get(object_id) or self.world.objects[object_id].name

    def prop(self, object_id: str, name: str) -> object:
        if name == "ODESC1" and object_id in self.state.odesc1:
            return self.state.odesc1[object_id]
        if name == "OSIZE" and object_id in self.state.osize:
            return self.state.osize[object_id]
        props = self.world.objects[object_id].props
        return props[name] if name in props else SLOT_DEFAULTS.get(name)

    def int_prop(self, object_id: str, name: str) -> int:
        value = self.prop(object_id, name)
        if isinstance(value, dict) and value.get("ref") == "BIGFIX":
            return BIGFIX
        assert isinstance(value, int), f"{object_id} {name} is {value!r}"
        return value

    def otval(self, object_id: str) -> int:
        """OTVAL: the value of a treasure in the trophy case, which a puzzle can change."""
        return self.state.otval.get(object_id, self.int_prop(object_id, "OTVAL"))

    def bit(self, object_id: str, name: str) -> bool:
        """TRNN: is the flag set on this object?"""
        return name in self.state.object_flags[object_id]

    def set_bit(self, object_id: str, name: str) -> None:
        self.state.object_flags[object_id].add(name)

    def clear_bit(self, object_id: str, name: str) -> None:
        self.state.object_flags[object_id].discard(name)

    def room_bit(self, room_id: str, name: str) -> bool:
        if name == "RSEENBIT":
            return room_id in self.state.seen_rooms
        return name in self.state.room_flags[room_id]

    def set_room_bit(self, room_id: str, name: str) -> None:
        """RTRO"""
        self.state.room_flags[room_id].add(name)

    def clear_room_bit(self, room_id: str, name: str) -> None:
        """RTRZ"""
        self.state.room_flags[room_id].discard(name)

    def door_key(self, door: str, room_id: str, other_room: str) -> str:
        """Which DOOR structure this is: the door object and the two rooms it joins."""
        return f"{door}@{'-'.join(sorted((room_id, other_room)))}"

    def flag(self, name: str) -> bool:
        return self.state.globals.get(name, False)

    def set_flag(self, name: str, value: bool) -> None:
        self.state.globals[name] = value

    def contents_of(self, holder: str) -> list[str]:
        return self.state.contents.get(holder, [])

    def holder_of(self, object_id: str) -> str | None:
        for holder, ids in self.state.contents.items():
            if object_id in ids:
                return holder
        return None

    def insert(self, object_id: str, holder: str) -> None:
        """INSERT-OBJECT / INSERT-INTO: new arrivals go to the front of the list."""
        self.state.contents.setdefault(holder, []).insert(0, object_id)

    def remove(self, object_id: str) -> None:
        holder = self.holder_of(object_id)
        if holder is not None:
            self.state.contents[holder].remove(object_id)

    def take_object(self, object_id: str) -> None:
        self.set_bit(object_id, "TOUCHBIT")
        self.insert(object_id, PLAYER)

    def see_inside(self, object_id: str) -> bool:
        return self.bit(object_id, "OVISON") and (
            self.bit(object_id, "TRANSBIT") or self.bit(object_id, "OPENBIT")
        )

    def weight(self, object_ids: list[str]) -> int:
        return sum(
            (0 if self.int_prop(i, "OSIZE") == BIGFIX else self.int_prop(i, "OSIZE"))
            + self.weight(self.contents_of(object_holder(i)))
            for i in object_ids
        )

    # ---- light and visibility -----------------------------------------------------------

    def _lights(self, object_ids: list[str]) -> bool:
        """LFCN: a lit object, or a visible open/transparent container holding one."""
        for oid in object_ids:
            if self.bit(oid, "ONBIT"):
                return True
            if self.see_inside(oid) and any(
                self.bit(inner, "ONBIT") for inner in self.contents_of(object_holder(oid))
            ):
                return True
        return False

    def lit(self, room_id: str | None = None) -> bool:
        """LIT?"""
        room_id = room_id or self.state.location
        if self.room_bit(room_id, "RLIGHTBIT"):
            return True
        if self._lights(self.contents_of(room_holder(room_id))):
            return True
        if room_id == self.state.location and self._lights(self.contents_of(PLAYER)):
            return True
        return self.flag("ALWAYS-LIT")

    # ---- scoring ------------------------------------------------------------------------

    @property
    def score_max(self) -> int:
        """SCORE-MAX: every object's OFVAL and OTVAL, every non-endgame room's value, and the
        light-shaft bonus that act2.mud adds by hand."""
        total = sum(
            self.int_prop(o, "OFVAL") + self.int_prop(o, "OTVAL") for o in self.world.objects
        )
        total += sum(r.value for r in self.world.rooms.values() if "RENDGAME" not in r.flags)
        return total + LIGHT_SHAFT_POINTS

    @property
    def eg_score_max(self) -> int:
        """EG-SCORE-MAX: the value of the end game's rooms."""
        return sum(r.value for r in self.world.rooms.values() if "RENDGAME" in r.flags)

    def score_upd(self, points: int) -> None:
        """SCORE-UPD: in the end game the points go to a score of their own."""
        if self.flag("END-GAME"):
            self.state.eg_score += points
            return
        self.state.raw_score += points
        self.state.score += points
        self.score_bless()

    def score_bless(self) -> None:
        """SCORE-BLESS: at full score (or within ten points of it after one death) the end game
        will be announced in fifteen moves."""
        top = self.score_max
        if self.state.score >= top or (self.state.deaths == 1 and self.state.score >= top - 10):
            self.clock_int("EGHER", 15, enable=True)

    def score_obj(self, object_id: str) -> None:
        value = self.int_prop(object_id, "OFVAL")
        if value > 0 and f"O:{object_id}" not in self.state.claimed:
            self.state.claimed.add(f"O:{object_id}")
            self.score_upd(value)

    def score_room(self, room_id: str) -> None:
        value = self.world.rooms[room_id].value
        if value > 0 and f"R:{room_id}" not in self.state.claimed:
            self.state.claimed.add(f"R:{room_id}")
            self.score_upd(value)

    # ---- movement -----------------------------------------------------------------------

    def room_gbits(self, room_id: str | None = None) -> frozenset[str]:
        """RGLOBAL of a room: the global objects (water, the house, ...) that can be named in it,
        including those a puzzle has added."""
        room_id = room_id or self.state.location
        return self.world.rooms[room_id].global_bits | self.state.room_gbits.get(room_id, set())

    def mung_room(self, room_id: str, text: str) -> None:
        """MUNG-ROOM: the room is wrecked; entering it only shows `text`."""
        self.set_room_bit(room_id, "RMUNGBIT")
        self.state.room_desc[room_id] = text

    def in_room(self, object_id: str) -> bool:
        """IN-ROOM?: lying here, or in a container that does or that can be searched from here."""
        holder = self.holder_of(object_id)
        if holder is None or not holder.startswith("O:"):
            return holder == room_holder(self.state.location)
        container = holder[2:]
        if self.holder_of(container) == room_holder(self.state.location):
            return True
        return self.bit(container, "SEARCHBIT") and self.in_room(container)

    def room_of(self, object_id: str) -> str | None:
        """OROOM, followed through containers: the room an object lies in, if it is in one."""
        holder = self.holder_of(object_id)
        while holder is not None and holder.startswith("O:"):
            holder = self.holder_of(holder[2:])
        return holder[2:] if holder is not None and holder.startswith("R:") else None

    def vehicle_type(self, vehicle: str) -> str | None:
        """OVTYPE: the room flag a vehicle needs (RWATERBIT for a boat); None if it has none."""
        value = self.prop(vehicle, "OVTYPE")
        return value["ref"] if isinstance(value, dict) and "ref" in value else None

    def goto(self, room_id: str) -> bool:
        """GOTO: move the player, and the vehicle they are in, unless the room cannot be
        entered like that."""
        vehicle = self.state.vehicle
        land = self.room_bit(room_id, "RLANDBIT")
        needed = self.vehicle_type(vehicle) if vehicle is not None else None
        suits = needed is not None and self.room_bit(room_id, needed)
        if (not land and (vehicle is None or not suits)) or (
            self.room_bit(self.state.location, "RLANDBIT")
            and land
            and vehicle is not None
            and needed != "RLANDBIT"
            and not suits
        ):
            if vehicle is not None:
                self.tell(f"You can't go there in a {self.name(vehicle)}.")
            elif not self.state.room_flags[room_id]:
                self.tell(
                    "\t\tHalt! Excavation in Progress!\n\t    Frobozz Magic Implementation Company"
                )
            else:
                self.tell("You can't go there without a vehicle.")
            return False
        if self.room_bit(room_id, "RMUNGBIT"):
            self.tell(
                self.state.room_desc.get(room_id) or self.world.rooms[room_id].description or ""
            )
            return True  # GOTO returns TELL's value: the caller describes the room you are in
        if self.winner is not None:
            move_actor(self, self.winner, room_id)
        if vehicle is not None:
            self.remove(vehicle)
            self.insert(vehicle, room_holder(room_id))
        self.state.location = room_id
        self.score_room(room_id)
        return True

    # ---- object and room actions --------------------------------------------------------

    def apply_object(self, object_id: str, cmd: Command) -> bool:
        """APPLY-OBJECT: run the object's action routine, if it has one."""
        action = self.obj(object_id).action
        if action is None:
            return False
        handler = registry.OBJECT_ACTIONS.get(action)
        if handler is None:
            raise registry.MissingAction(f"object action {action} (on {object_id})")
        return handler(self, cmd)

    def object_action(self, cmd: Command) -> bool:
        """OBJECT-ACTION: the indirect object gets the first chance, then the direct one."""
        if cmd.prsi is not None and self.apply_object(cmd.prsi, cmd):
            return True
        return cmd.prso is not None and self.apply_object(cmd.prso, cmd)

    def vehicle_hook(self, cmd: Command, phase: str) -> bool:
        """READ-IN and READ-OUT: the vehicle the player is in gets to see the command before
        its verb runs ("IN": true means it dealt with it) and after the turn ("OUT")."""
        vehicle = self.state.vehicle
        if vehicle is None:
            return False
        action = self.obj(vehicle).action
        if action is None:
            return False
        routine = registry.VEHICLE_ACTIONS.get(action)
        if routine is None:
            raise registry.MissingAction(f"vehicle action {action} (on {vehicle})")
        return routine(self, cmd, phase)

    def apply_player_action(self, cmd: Command) -> bool:
        """The player's own action routine (AACTION), which gets the command before any verb.
        When it returns true the turn ends there, without the clocks."""
        action = self.state.player_action
        if action is None:
            return False
        handler = registry.OBJECT_ACTIONS.get(action)
        if handler is None:
            raise registry.MissingAction(f"player action {action}")
        return handler(self, cmd)

    def apply_room_action(self, room_id: str, verb: str) -> bool:
        action = self.world.rooms[room_id].action
        if action is None:
            return False
        handler = registry.ROOM_ACTIONS.get(action)
        if handler is None:
            raise registry.MissingAction(f"room action {action} (in {room_id})")
        return handler(self, verb)

    def perform_done(self, clear_object: bool = True) -> None:
        """After ROOM-INFO runs a room action it replaces the verb with a no-op (FOO), so the
        room action is not run a second time for the same command. Only the LOOK branch also
        clears PRSO."""
        if self.cmd is not None:
            self.cmd.verb = "FOO"
            if clear_object:
                self.cmd.prso = None

    # ---- clocks ---------------------------------------------------------------------------

    def clock_int(self, event: str, ticks: int | None = None, enable: bool = False) -> None:
        """CLOCK-INT: register the event with the demon (newest first), optionally setting
        its tick and enabling it."""
        if event not in self.state.clock_order:
            self.state.clock_order.insert(0, event)
        clock = self.state.clocks[event]
        if enable:
            clock.enabled = True
        if ticks is not None:
            clock.tick = ticks

    def clock_enable(self, event: str) -> None:
        self.state.clocks[event].enabled = True

    def clock_disable(self, event: str) -> None:
        self.state.clocks[event].enabled = False

    def perform(self, action: str, verb: str) -> bool:
        """PERFORM: run an object or room action routine as if `verb` had been typed."""
        saved, self.cmd = self.cmd, Command(verb=verb)
        try:
            if (object_handler := registry.OBJECT_ACTIONS.get(action)) is not None:
                return object_handler(self, self.cmd)
            if (room_handler := registry.ROOM_ACTIONS.get(action)) is not None:
                return room_handler(self, verb)
            raise registry.MissingAction(f"clock action {action} ({verb})")
        finally:
            self.cmd = saved

    def perform_verb(self, verb: str, prso: str | None, prsi: str | None = None) -> bool:
        """PERFORM with a verb routine: run another verb as if it had been typed."""
        handler = registry.VERBS.get(verb)
        if handler is None:
            raise registry.MissingAction(f"verb {verb}")
        saved, self.cmd = self.cmd, Command(verb=verb, prso=prso, prsi=prsi)
        try:
            return handler(self, self.cmd)
        finally:
            self.cmd = saved

    def clock_demon(self) -> bool:
        """CLOCK-DEMON: count down every enabled event and run those that reach zero. Like the
        source it only runs when the command parsed. Returns whether any event fired."""
        if not self.parse_won:
            return False
        fired = False
        for event in list(self.state.clock_order):
            clock = self.state.clocks[event]
            if not clock.enabled or clock.tick == 0:
                continue
            if clock.tick > 0:
                clock.tick -= 1
                if clock.tick != 0:
                    continue
            fired = True
            self.perform(self.world.clocks[event].action, "C-INT")
        return fired

    # ---- the loop -----------------------------------------------------------------------

    def _output(self) -> str:
        text = "".join(self._out)
        self._out = []
        return text.removesuffix("\n")

    def begin(self) -> str:
        """What the game prints before the first prompt: the starting room."""
        from phork.engine.describe import room_info

        room_info(self)
        return self._output()

    def execute(self, line: str) -> str:
        """RDCOM: lex and parse one input, run the verb, the room action and the clocks. A
        command followed by THEN leaves the rest for the next pass of the loop."""
        if not line.strip() or line.startswith(";"):
            return ""
        self.told = False
        now = self.clock()
        self.state.played += now - self._mark
        self._mark = now
        tokens, note = lex(line)
        self.quoted = quoted_parts(line)
        if note is not None:
            self.tell(note)
        while True:
            try:
                self._command(tokens)
            except registry.MissingAction as missing:
                missing.output = self._output()
                raise
            if self.finished:
                break
            if self.state.parse_cont is None or not self.lit():
                self.state.parse_cont = None
                break
            tokens = self.state.parse_cont
            self.quoted = ([], [])
        output = self._output()
        if self.scripting:
            self.store.append(SCRIPT_FILE, f"> {line}\n{output}\n\n")
        return output

    def restart(self) -> None:
        """Begin the dungeon again from the first room."""
        self.state = State.initial(self.world)
        self.restarted = True
        self.cmd = None
        self.parse_won = False

    def _command(self, tokens: list[tuple[str, str]]) -> None:
        self.state.moves += 1
        cmd = Command()
        self.cmd = cmd
        self.parse_won = Parser(self).eparse(tokens, cmd)
        if self.parse_won:
            if self.apply_player_action(cmd):
                return
            handler = registry.VERBS.get(cmd.verb or "")
            if handler is None:
                raise registry.MissingAction(f"verb {cmd.verb}")
            was_lit, here = self.lit(), self.state.location
            won = not self.vehicle_hook(cmd, "IN") and handler(self, cmd)
            if self.finished:
                return
            if self.restarted:
                self.restarted = False
                return
            if self.cmd is not None:
                cmd = self.cmd  # telling an actor leaves the actor's command behind
            if won:
                if not was_lit and self.state.location == here and self.lit():
                    from phork.engine.describe import room_info

                    # PERFORM ROOM-INFO LOOK puts the command back as it was typed afterwards
                    typed = (cmd.verb, cmd.prso, cmd.prsi)
                    room_info(self)
                    cmd.verb, cmd.prso, cmd.prsi = typed
                self.apply_room_action(self.state.location, cmd.verb or "")
        if not self.told:
            self.tell("Nothing happens.")
        if self.skip_demons:
            self.skip_demons = False
        else:
            self.clock_demon()
            for daemon in registry.DAEMONS:
                daemon(self)
        if self.parse_won:
            self.vehicle_hook(cmd, "OUT")
