"""The game loop and the small object-model API that verbs and actions are written against.

Method names follow the original routines where there is one (insert, remove, take_object,
lit, score_obj, ...), so ported routines read like the MDL they come from.
"""

from __future__ import annotations

import random
from collections.abc import Iterator

from phork.engine import registry
from phork.engine.parser import Command, parse
from phork.model import PLAYER, GameObject, Room, State, World, object_holder, room_holder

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
}


class Game:
    def __init__(
        self, world: World, state: State | None = None, rng: random.Random | None = None
    ) -> None:
        self.world = world
        self.state = state or State.initial(world)
        self.rng = rng or random.Random()
        self.finished = False
        self.cmd: Command | None = None  # the current command: PRSA, PRSO and PRSI in the source
        self.parse_won = False  # PARSE-WON: the command parsed, which lets clocks run
        self._out: list[str] = []
        vocab = world.vocabulary
        self._known_words = (
            set(vocab.verbs) | set(vocab.directions) | set(vocab.prepositions) | set(vocab.buzz)
        )
        for obj in world.objects.values():
            self._known_words |= obj.names | obj.adjectives

    # ---- output -------------------------------------------------------------------------

    def tell(self, text: str, *, end: str = "\n") -> None:
        """TELL: `end` is "\\n" for POST-CRLF and "" for a call that continues the line."""
        self._out.append(text + end)

    def pick_one(self, name: str) -> str:
        """PICK-ONE from a named list of messages (YUKS, DUMMY, ...)."""
        messages = self.world.strings[name]
        assert isinstance(messages, list)
        return self.rng.choice(messages)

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

    def prop(self, object_id: str, name: str) -> object:
        props = self.world.objects[object_id].props
        return props[name] if name in props else SLOT_DEFAULTS.get(name)

    def int_prop(self, object_id: str, name: str) -> int:
        value = self.prop(object_id, name)
        if isinstance(value, dict):  # a symbolic value such as BIGFIX: size is not counted
            return 0 if name == "OSIZE" else 1
        assert isinstance(value, int)
        return value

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
        return name in self.world.rooms[room_id].flags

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
            self.int_prop(i, "OSIZE") + self.weight(self.contents_of(object_holder(i)))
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

    def _visible_in(self, holder: str) -> Iterator[str]:
        for oid in self.contents_of(holder):
            if self.bit(oid, "OVISON"):
                yield oid
                if self.see_inside(oid):
                    yield from self._visible_in(object_holder(oid))

    def accessible(self) -> list[str]:
        """Objects the player can currently name, nearest first (room, then inventory)."""
        found: list[str] = []
        if self.lit():
            found += self._visible_in(room_holder(self.state.location))
        found += self._visible_in(PLAYER)
        room = self.room
        for obj in self.world.objects.values():
            if obj.scope == "global" and (
                obj.global_bit is None or obj.global_bit in room.global_bits
            ):
                found.append(obj.id)
        return list(dict.fromkeys(found))

    def resolve(self, words: tuple[str, ...]) -> list[str]:
        noun, adjectives = words[-1], words[:-1]
        return [
            oid
            for oid in self.accessible()
            if noun in self.obj(oid).names
            and all(a in self.obj(oid).adjectives for a in adjectives)
        ]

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

    def score_upd(self, points: int) -> None:
        self.state.raw_score += points
        self.state.score += points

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

    def goto(self, room_id: str) -> bool:
        """GOTO: move the player, unless the room cannot be entered on foot."""
        if not self.room_bit(room_id, "RLANDBIT"):
            if not self.world.rooms[room_id].flags:
                self.tell(
                    "\t\tHalt! Excavation in Progress!\n\t    Frobozz Magic Implementation Company"
                )
            else:
                self.tell("You can't go there without a vehicle.")
            return False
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

    def perform_done(self) -> None:
        """After ROOM-INFO runs a room action it replaces the verb with a no-op (FOO), so the
        room action is not run a second time for the same command."""
        if self.cmd is not None:
            self.cmd.verb = "FOO"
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

    def _unknown_word(self, cmd: Command) -> str | None:
        typed = list(zip(cmd.direct, cmd.direct_text.split(), strict=False))
        typed += zip(cmd.indirect, cmd.indirect_text.split(), strict=False)
        return next((raw for word, raw in typed if word not in self._known_words), None)

    def _resolve_command(self, cmd: Command) -> bool:
        if (unknown := self._unknown_word(cmd)) is not None:
            self.tell(f"I don't know the word '{unknown}'.")
            return False
        verb_name = self.world.vocabulary.verb_strings.get(cmd.verb or "", "")
        for words, text, attr in (
            (cmd.direct, cmd.direct_text, "prso"),
            (cmd.indirect, cmd.indirect_text, "prsi"),
        ):
            if not words:
                continue
            matches = self.resolve(words)
            if not matches:
                if self.lit():
                    self.tell(f"I can't see any {text} here.")
                else:
                    self.tell("It is too dark in here to see.")
                return False
            if len(matches) > 1:
                self.tell(
                    f"Which {text} should I {verb_name.lower()}?" if verb_name else f"Which {text}?"
                )
                return False
            setattr(cmd, attr, matches[0])
        return True

    def execute(self, line: str) -> str:
        """RDCOM: parse one command; give the player's own action (the dead) the first say, then
        run its verb and the room action; finally the clock demon and the daemons."""
        cmd = parse(line, self.world.vocabulary)
        if cmd.verb is None and cmd.unknown is None:
            return ""
        self.state.moves += 1
        self.cmd = cmd
        self.parse_won = False
        if cmd.unknown is not None:
            self.tell(f"I don't know the word '{cmd.unknown}'.")
        elif self._resolve_command(cmd):
            self.parse_won = True
            if self.apply_player_action(cmd):
                return self._output()
            handler = registry.VERBS.get(cmd.verb or "")
            if handler is None:
                raise registry.MissingAction(f"verb {cmd.verb}")
            was_lit, here = self.lit(), self.state.location
            won = handler(self, cmd)
            if self.finished:
                return self._output()
            if won:
                if not was_lit and self.state.location == here and self.lit():
                    from phork.engine.describe import room_info

                    room_info(self)
                self.apply_room_action(self.state.location, cmd.verb or "")
        self.clock_demon()
        for daemon in registry.DAEMONS:
            daemon(self)
        return self._output()
