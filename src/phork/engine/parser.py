"""Command parser: a port of parser.mud (LEX, EPARSE, SPARSE, SYN-MATCH, GWIM, orphans).

Input is cut into words (`lex`), each word is looked up in the source's vocabulary tables
(`_Sparse`), and the objects found are matched against the syntaxes of the verb
(`Parser.syn_match`). When something is missing the parser tries to guess it from what the
player carries or what lies in the room (GWIM), or asks for it and remembers the half-finished
command as an "orphan" that the next input may complete ("Take what?" ... "the lamp").

Names follow the source: orphan, stuff_obj, take_it, search_list, ... Object ids are the
source's five-letter ids; a Phrase is a preposition with its object ("in the case").
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from phork.model import Orphan, Phrase, Slot, Syntax, Varg

if TYPE_CHECKING:
    from phork.engine.game import Game

WORD_LENGTH: Final = 5
LEXSIZE: Final = 30  # LEXV holds this many words; the rest of a long input is ignored
BREAKS: Final = "\"' \t:.,?!\n"  # BRKS: characters that end a word
BUNCH_OBJECT: Final = "*BUN*"
EXCEPT_OBJECT: Final = "EXCEP"
IT_OBJECT: Final = "IT"
BUNCHERS: Final = ("TAKE", "DROP", "PUT", "COUNT")  # verbs that accept "all", "x and y", ...
# "all", "treasures" and "possessions" remember themselves for "... but ..." in one of these
BUNCH_BITS: Final = {"EVERY": "CLIMBBIT", "VALUA": "TIEBIT", "POSSE": "STAGGERED"}

Token = tuple[str, str]  # the word as the parser compares it, and as it was typed


class _Special:
    """The two kinds of FALSE that GET-OBJECT and SEARCH-LIST return besides plain failure."""

    def __init__(self, name: str) -> None:
        self.name = name

    def __repr__(self) -> str:
        return self.name


AMBIGUOUS: Final = _Special("NEFALS")  # more than one object fits
UNREACHABLE: Final = _Special("NEFALS2")  # the object cannot be reached from the vehicle
Lookup = str | _Special | None


@dataclass
class Command:
    """PRSA, PRSO and PRSI: the verb id, the objects, and the direction for WALK."""

    verb: str | None = None
    prso: str | None = None
    prsi: str | None = None
    direction: str | None = None


@dataclass
class _ParseVector:
    """PRSVEC while it is being filled in: the action, then up to two objects or phrases."""

    action: str | None = None
    verb: str | None = None
    slots: list[Slot] = field(default_factory=lambda: [None, None])
    direction: str | None = None


def lex(line: str) -> tuple[list[Token], str | None]:
    """LEX: split a line into (word, as-typed) pairs. `,` becomes AND and `.` THEN; a quote or
    a `;` ends the input. Also returns a message if the input was too long."""
    if line.startswith("?"):
        return [("HELP", "?")], None
    tokens: list[Token] = []
    ignored: str | None = None
    word = ""
    start = 0

    def flush() -> None:
        nonlocal word, ignored
        if word and ignored is None:
            if len(tokens) >= LEXSIZE - 1:
                ignored = line[start:].rstrip()
            else:
                tokens.append((word[:WORD_LENGTH].upper(), word))
        word = ""

    def mark(name: str) -> None:
        if ignored is None and not (tokens and tokens[-1][0] in ("AND", "THEN")):
            tokens.append((name, name.lower()))

    for position, char in enumerate(line):
        if char in "'\"":
            word = ""  # the source leaves an empty slot here, which ends the parse
            break
        if char == ";":
            flush()
            break
        if char in BREAKS:
            flush()
            if char == ",":
                mark("AND")
            elif char == ".":
                mark("THEN")
        else:
            if not word:
                start = position
            word += char
    else:
        flush()
    while tokens and tokens[-1][0] in ("AND", "THEN"):
        tokens.pop()
    return tokens, (f"Input ignored: '{ignored}'." if ignored is not None else None)


def quoted_parts(line: str) -> tuple[list[Token], list[Token]]:
    """What LEX keeps beyond the first quote, where the parse stops: the words between the first
    and the second quote (the argument of ANSWER), and the words after the second."""
    marks = [i for i, char in enumerate(line) if char in "'\""]
    if not marks:
        return [], []
    end = marks[1] if len(marks) > 1 else len(line)
    after = line[end + 1 :] if len(marks) > 1 else ""
    return lex(line[marks[0] + 1 : end])[0], lex(after)[0]


class Parser:
    """One parse of one input. The state that outlives it (orphans, "it", the rest of a THEN
    command) lives in `game.state`."""

    def __init__(self, game: Game, quiet: bool = False) -> None:
        self.g = game
        self.vocab = game.world.vocabulary
        self.quiet = quiet  # VB: say nothing about failures
        self.bunch: list[str] = []  # BUNCH: the objects of "take a, b and c", in order

    # ---- small helpers ---------------------------------------------------------------------

    def say(self, text: str) -> None:
        if not self.quiet:
            self.g.tell(text)

    @property
    def here(self) -> str:
        return self.g.state.location

    @property
    def orphan(self) -> Orphan:
        return self.g.state.orphan

    def aobjs(self) -> list[str]:
        return self.g.contents_of("PLAYER")

    def robjs(self) -> list[str]:
        return self.g.contents_of(f"R:{self.here}")

    def name_of(self, oid: str) -> str:
        return self.g.obj(oid).name

    def has_adjectives(self, oid: str) -> bool:
        return bool(self.g.obj(oid).adjectives)

    def trnn(self, oid: str, bits: frozenset[str] | None) -> bool:
        """TRNN with a syntax's flag spec: None is -1 (any flag), empty is 0 (none)."""
        flags = self.g.state.object_flags[oid]
        return bool(flags) if bits is None else bool(flags & bits)

    def in_room(self, oid: str) -> bool:
        """IN-ROOM?: lying in the room, or in a searchable container that does."""
        holder = self.g.holder_of(oid)
        if holder is not None and holder.startswith("O:"):
            container = holder[2:]
            if self.g.holder_of(container) == f"R:{self.here}":
                return True
            return self.g.bit(container, "SEARCHBIT") and self.in_room(container)
        return holder == f"R:{self.here}"

    def set_orphan(
        self,
        flag: bool,
        action: str | None = None,
        slot1: Slot = None,
        prep: str | None = None,
        name: str | None = None,
        slot2: Slot = None,
    ) -> None:
        """ORPHAN"""
        o = self.orphan
        if flag:
            o.flag, o.verb, o.slot1, o.prep, o.name, o.slot2 = (
                True,
                action,
                slot1,
                prep,
                name,
                slot2,
            )
        else:
            o.flag = False

    # ---- EPARSE ----------------------------------------------------------------------------

    def eparse(self, tokens: list[Token], cmd: Command) -> bool:
        """EPARSE: parse the words into `cmd`. False means the input was not understood (the
        reason has been printed) or needs more from the player."""
        g, state = self.g, self.g.state
        for bit in BUNCH_BITS.values():
            g.clear_bit(BUNCH_OBJECT, bit)
        first = tokens[0][0] if tokens else ""
        if first == "AGAIN":
            tokens = list(state.last_words)
        elif first in ("OOPS", "O") and state.unknown_words is not None:
            old, index = state.unknown_words
            tokens = [*old[:index], tokens[1], *old[index + 1 :]] if len(tokens) > 1 else old
        state.unknown_words = None
        state.parse_cont = None
        if not tokens:
            self.say("Beg pardon?")
            return False
        if first != "AGAIN":
            state.last_words = list(tokens)
        result = _Sparse(self, tokens).run()
        if result is None:
            return False
        if isinstance(result, str):  # a direction: the command is complete
            self.set_orphan(False)
            cmd.verb, cmd.direction = "WALK", result
            return True
        if not self.syn_match(result):
            return False
        self.set_orphan(False)
        obj = result.slots[0]
        if isinstance(obj, str):
            state.last_it = self.bunch[-1] if obj == BUNCH_OBJECT and self.bunch else obj
        verb = result.verb or ""
        if isinstance(obj, str) and g.bit(obj, "BUNCHBIT"):
            if verb in BUNCHERS:
                if obj == BUNCH_OBJECT:
                    g.bunch_verb = verb
                    verb = "BUNCH"
            else:
                self.say(f"Multiple inputs cannot be used with '{verb}'.")
                return False
        cmd.verb = verb
        cmd.prso = obj if isinstance(obj, str) else None
        second = result.slots[1]
        cmd.prsi = second if isinstance(second, str) else None
        g.bunch = list(self.bunch)
        return True

    # ---- SYN-MATCH -------------------------------------------------------------------------

    def syn_equal(self, varg: Varg, slot: Slot) -> bool:
        """SYN-EQUAL: is this object (with the right preposition) acceptable in the slot?"""
        if isinstance(slot, Phrase):
            return varg.prep == slot.prep and self.trnn(slot.obj, varg.bits)
        if isinstance(slot, str):
            return varg.prep is None and self.trnn(slot, varg.bits)
        return varg.bits is not None and not varg.bits

    def syn_match(self, pv: _ParseVector) -> bool:
        """SYN-MATCH: find the syntax of the verb that fits, completing the objects when the
        player left them out. When none fits, the DRIVER syntax asks for what is missing."""
        action = pv.action or ""
        o1, o2 = pv.slots
        driver_force: Syntax | None = None
        drive: Syntax | None = None
        gwim_found: str | None = None
        orph = self.orphan
        orphan_prep = orph.prep if orph.flag else None

        for syn in self.vocab.syntax[action]:
            if self.syn_equal(syn.direct, o1):
                if self.syn_equal(syn.indirect, o2):
                    if syn.flip:
                        pv.slots[0], pv.slots[1] = o2, o1
                    pv.verb = syn.verb
                    return self.take_it_or_leave_it(syn, pv)
                if o2 is None:
                    if syn.driver:
                        driver_force = syn
                    elif orphan_prep is None or orphan_prep == syn.indirect.prep:
                        drive = syn
                continue
            if o2 is None and self.syn_equal(syn.indirect, o1):
                # "kill with knife": the object fits the other slot
                pv.slots[1] = o2 = o1
                o1 = None
            if o1 is None:
                if syn.driver:
                    driver_force = syn
                elif orphan_prep is None or orphan_prep == syn.direct.prep:
                    drive = syn

        chosen = driver_force or drive
        if chosen is None:
            self.g.tell("I can't make sense out of that.")
            return False
        spec = chosen.direct
        if (
            o1 is None
            and (spec.bits is None or spec.bits)
            and not self.orfeo(1, spec, pv)
            and (gwim_found := self.gwim_slot(1, spec, pv)) is None
        ):
            self.set_orphan(True, action, None, spec.prep, None, pv.slots[1])
            return self.ortell(spec, action, None, pv.slots[1])
        if gwim_found is not None:
            o1 = gwim_found
        spec = chosen.indirect
        if (
            o2 is None
            and (spec.bits is None or spec.bits)
            and not self.orfeo(2, spec, pv)
            and self.gwim_slot(2, spec, pv) is None
        ):
            kept = o1 or (orph.slot1 if orph.flag else None)
            self.set_orphan(True, action, kept, spec.prep)
            return self.ortell(spec, action, gwim_found, None)
        pv.verb = chosen.verb
        return self.take_it_or_leave_it(chosen, pv)

    def orfeo(self, slot: int, spec: Varg, pv: _ParseVector) -> Slot:
        """ORFEO: fill an empty slot from the orphan, if the orphan fits it."""
        orph = self.orphan
        if not orph.flag:
            return None
        candidate = orph.slot1 if slot == 1 else orph.slot2
        if candidate is not None and self.syn_equal(spec, candidate):
            pv.slots[slot - 1] = candidate
            return candidate
        return None

    def ortell(self, spec: Varg, action: str, gwim: str | None, slot2: Slot) -> bool:
        """ORTELL: say what is missing ("Take what?"). Always false."""
        name = self.vocab.verb_strings[action]
        if spec.prep:
            guess = f"{name} {self.name_of(gwim)} " if gwim else ""
            self.g.tell(f"{guess}{spec.prep.lower()} what?")
        elif isinstance(slot2, Phrase):
            self.g.tell(f"{name} what {slot2.prep.lower()} the {self.name_of(slot2.obj)}?")
        else:
            self.g.tell(f"{name} what?")
        return False

    # ---- TAKE-IT-OR-LEAVE-IT ---------------------------------------------------------------

    def take_it_or_leave_it(self, syn: Syntax, pv: _ParseVector) -> bool:
        """Finish the parse vector: flatten phrases to objects and take what the syntax asks
        the player to hold."""
        first = pv.slots[0]
        obj1 = first if isinstance(first, str) else first.obj if isinstance(first, Phrase) else None
        pv.slots[0] = obj1
        if obj1 == BUNCH_OBJECT:
            self.g.bunch_syn = syn
        elif obj1 is not None and not self.take_it(obj1, syn.direct):
            return False
        second = pv.slots[1]
        obj2 = (
            second
            if isinstance(second, str)
            else second.obj
            if isinstance(second, Phrase)
            else None
        )
        pv.slots[1] = obj2
        return obj2 is None or self.take_it(obj2, syn.indirect)

    def take_it(self, oid: str, spec: Varg) -> bool:
        """TAKE-IT: apply the syntax's rules about holding the object, taking it when asked."""
        g = self.g
        obj = g.obj(oid)
        if obj.scope == "global" and obj.global_bit is None:
            return True
        container = g.holder_of(oid)
        if (
            spec.reach
            and container
            and container.startswith("O:")
            and not g.bit(container[2:], "OPENBIT")
        ):
            g.tell(f"I can't reach the {obj.name}.")
            return False
        if not spec.room:
            if not self.in_room(oid):
                return True
            g.tell(f"You don't have the {obj.name}.")
            return False
        if not spec.try_take:
            if not spec.have:
                return True
            if not self.in_room(oid):
                return True
            g.tell(f"You don't have the {obj.name}.")
            return False
        if not self.in_room(oid):
            return True
        if g.bit(oid, "TAKEBIT") and isinstance(self.search_list(oid, self.robjs(), None), str):
            if g.lit():
                return self.do_take(oid)
            g.tell("It is too dark in here to see.")
            return False
        if not spec.have:
            return True
        g.tell(f"You can't take the {obj.name}.")
        return False

    def do_take(self, oid: str) -> bool:
        """DO-TAKE: perform TAKE on the object, as if the player had typed it."""
        from phork.engine import registry

        g = self.g
        if g.gwim_disabled:
            return False
        handler = registry.VERBS.get("TAKE")
        if handler is None:
            raise registry.MissingAction("verb TAKE")
        saved, g.cmd = g.cmd, Command(verb="TAKE", prso=oid)
        try:
            return handler(g, g.cmd)
        finally:
            g.cmd = saved

    # ---- GWIM and FWIM ---------------------------------------------------------------------

    def gwim_slot(self, slot: int, spec: Varg, pv: _ParseVector) -> str | None:
        """GWIM-SLOT: guess a missing object and put it in the slot."""
        if self.g.gwim_disabled:
            return None
        found = self.gwim(spec.fwim, spec)
        if isinstance(found, str):
            pv.slots[slot - 1] = found
            return found
        return None

    def gwim(self, bits: frozenset[str] | None, spec: Varg) -> Lookup:
        """GWIM: the one object, held or lying here, that would fit; taking it if need be."""
        g = self.g
        care = spec.have
        held: Lookup = None
        if spec.hand:
            held = self.fwim(bits, self.aobjs(), not care)
        if (held is None or isinstance(held, str)) and spec.room and g.lit():
            room_obj = self.fwim(bits, self.robjs(), not care)
            vehicle = g.state.vehicle
            if isinstance(room_obj, str) and (
                vehicle is None
                or vehicle == room_obj
                or room_obj in g.contents_of(f"O:{vehicle}")
                or g.bit(room_obj, "FINDMEBIT")
            ):
                if held is None and self.take_it(room_obj, spec):
                    return room_obj
                return None
            if room_obj is not None:
                return AMBIGUOUS
            return held
        return held

    def fwim(self, bits: frozenset[str] | None, objs: list[str], no_care: bool) -> Lookup:
        """FWIM: the single visible object (takeable unless `no_care`) with the flags, looking
        inside open containers too; AMBIGUOUS if there are several."""
        g = self.g
        found: str | None = None
        for oid in objs:
            if g.bit(oid, "OVISON"):
                if (no_care or g.bit(oid, "TAKEBIT")) and self.trnn(oid, bits):
                    if found is not None:
                        return AMBIGUOUS
                    found = oid
                if g.bit(oid, "OPENBIT"):
                    for inner in g.contents_of(f"O:{oid}"):
                        if g.bit(inner, "OVISON") and self.trnn(inner, bits):
                            if found is not None:
                                return AMBIGUOUS
                            found = inner
        return found

    # ---- finding objects by name -----------------------------------------------------------

    def this_it(self, name: str, oid: str, adj: str | None, glob: bool) -> bool:
        """THIS-IT?: does the word (and adjective) describe this object?"""
        obj = self.g.obj(oid)
        if glob and not (obj.global_bit is None or obj.global_bit in self.g.room.global_bits):
            return False
        if not self.g.bit(oid, "OVISON") or name not in obj.names:
            return False
        return adj is None or adj in obj.adjectives

    def search_list(
        self, name: str, objs: list[str], adj: str | None, first: bool = True, glob: bool = False
    ) -> Lookup:
        """SEARCH-LIST: the one object in the list (and one level into open containers) that
        the words describe."""
        g = self.g
        found: str | None = None
        ambiguous_empty = False
        for oid in objs:
            if self.this_it(name, oid, adj, glob):
                if found is not None:
                    if adj is not None:
                        return AMBIGUOUS
                    if not self.has_adjectives(found) and not self.has_adjectives(oid):
                        return AMBIGUOUS
                    if not self.has_adjectives(oid):
                        found = oid
                    else:
                        ambiguous_empty = True
                else:
                    found = oid
            if (
                g.bit(oid, "OVISON")
                and (g.bit(oid, "OPENBIT") or g.bit(oid, "TRANSBIT"))
                and (first or g.bit(oid, "SEARCHBIT"))
            ):
                inner = self.search_list(name, g.contents_of(f"O:{oid}"), adj, first=False)
                if isinstance(inner, str):
                    if found is not None:
                        return AMBIGUOUS
                    found = inner
                elif inner is AMBIGUOUS:
                    return AMBIGUOUS
        if ambiguous_empty and found is not None and self.has_adjectives(found):
            return AMBIGUOUS
        return found

    def get_object(self, name: str, adj: str | None) -> Lookup:
        """GET-OBJECT: the accessible object a word (with adjective) names: in the room, the
        vehicle, what the player carries, or a global object such as the sky or the player."""
        g = self.g
        vehicle = g.state.vehicle
        lit = g.lit()
        found: Lookup = None
        seen: str | None = None
        cant_reach = False
        if lit:
            found = self.search_list(name, self.robjs(), adj)
            if isinstance(found, str):
                if (
                    vehicle is not None
                    and found != vehicle
                    and found not in g.contents_of(f"O:{vehicle}")
                    and not g.bit(found, "FINDMEBIT")
                ):
                    cant_reach = True
                else:
                    seen = found
            elif found is AMBIGUOUS:
                return AMBIGUOUS
        if vehicle is not None:
            found = self.search_list(name, g.contents_of(f"O:{vehicle}"), adj)
            if isinstance(found, str):
                cant_reach = False
                seen = found
            elif found is not None:
                return AMBIGUOUS
        found = self.search_list(name, self.aobjs(), adj)
        if isinstance(found, str):
            if seen is None:
                return found
            if adj is not None:
                return AMBIGUOUS
            if self.has_adjectives(found) == self.has_adjectives(seen):
                return AMBIGUOUS
            return seen if self.has_adjectives(found) else found
        if found is AMBIGUOUS:
            return AMBIGUOUS
        if cant_reach:
            return UNREACHABLE
        if seen is not None:
            return seen
        global_found = self.search_list(name, self.global_objects(), adj, glob=True)
        if isinstance(global_found, str):
            return global_found
        if adj is not None:
            candidate = self.vocab.objects.get(name)
            if candidate is not None:
                obj = g.obj(candidate)
                if obj.global_bit is not None and obj.global_bit in g.room.global_bits:
                    return candidate
        return None

    def global_objects(self) -> list[str]:
        return [o.id for o in self.g.world.objects.values() if o.scope == "global"]

    def get_it_obj(self) -> str | None:
        """GET-IT-OBJ: what "it" means: whatever the last command was about, if still here."""
        g = self.g
        slot = self.orphan.slot1
        if isinstance(slot, str) and (self.in_room(slot) or slot in self.aobjs()):
            return slot
        last = g.state.last_it
        if self.in_room(last) or last in self.aobjs():
            return last
        visible_here = [o for o in self.robjs() if g.bit(o, "OVISON")]
        if visible_here:
            return visible_here[-1]
        visible_held = [o for o in self.aobjs() if g.bit(o, "OVISON")]
        if visible_held:
            return visible_held[-1]
        found = self.get_object(last, None)
        return found if isinstance(found, str) else None


class _Sparse:
    """SPARSE: the first phase of parsing. Walks the words once, keeping what the source keeps
    in local variables: the action, the pending preposition and adjective, the objects stored so
    far (PVR) and the objects of an "and" list (BUNCH)."""

    def __init__(self, parser: Parser, tokens: list[Token]) -> None:
        self.p = parser
        self.g = parser.g
        self.vocab = parser.vocab
        self.tokens = tokens
        self.pv = _ParseVector()
        self.stored = 0  # how many object slots are filled
        self.action: str | None = None
        self.prep: str | None = None
        self.adj: str | None = None
        self.obj: str | None = None  # OBJ: the last object looked up
        self.and_flag = False
        self.bunch_flag = False
        self.and_loc: int | None = None
        self.bunch: list[str] = []

    # ---- the second phase of SPARSE ---------------------------------------------------------

    def run(self) -> _ParseVector | str | None:
        p = self.p
        orph = p.orphan
        tokens = self.tokens
        for index, (word, _text) in enumerate(tokens):
            if self._skip_marker(index, word):
                if word == "THEN":
                    break
                continue
            if not self._word(index):
                return None
        pv = self.pv
        if self.and_loc is not None:
            pv.slots[self.and_loc] = BUNCH_OBJECT
            p.bunch = self.bunch
        if pv.verb == "WALK":
            return pv.direction

        if self.adj:
            found = p.get_object(self.adj, None)
            if isinstance(found, str) and self.stuff(found):
                self.prep = self.adj = None
            else:
                if not isinstance(found, str):
                    p.say(f"I can't see any {self.adj.lower()} here.")
                return None
        if self.action is None:
            self.action = orph.verb if orph.flag else None
            if self.action is None:
                first = pv.slots[0]
                if isinstance(first, str):
                    p.say(f"What should I do with the {p.name_of(first)}?")
                else:
                    p.say("Huh?")
                p.set_orphan(True, None, first)
                return None
        pv.action = self.action
        slot = pv.slots[0]
        orphan_object = (
            slot if isinstance(slot, str) else slot.obj if isinstance(slot, Phrase) else None
        )
        if (
            orph.flag
            and orph.prep
            and pv.slots[1] is None
            and not self.prep
            and pv.action == orph.verb
            and orphan_object
        ):
            phrase = Phrase(orph.prep, orphan_object)
            if orph.slot1 is not None:
                pv.slots[0], pv.slots[1] = orph.slot1, phrase
            else:
                pv.slots[0] = phrase
        if self.prep:
            last = pv.slots[self.stored - 1] if self.stored else None
            if isinstance(last, str):
                # "pick lamp up" means "pick up lamp"
                pv.slots[self.stored - 1] = Phrase(self.prep, self.obj or last)
                return pv
            p.set_orphan(True, self.action, None, self.prep)
        return pv

    # ---- one word ---------------------------------------------------------------------------

    def _skip_marker(self, index: int, word: str) -> bool:
        """THEN ends the command (the rest waits for the next turn) and AND continues a list."""
        if word == "THEN":
            if index + 1 < len(self.tokens):
                self.g.state.parse_cont = list(self.tokens[index + 1 :])
            return True
        if word == "AND":
            if index + 1 < len(self.tokens):
                self.and_flag = True
            return True
        return False

    def stuff(self, obj: str) -> bool:
        """STUFF-OBJ: store an object, with its preposition if there is one, in the next slot."""
        p, pv = self.p, self.pv
        if self.prep == "OF":
            if self.stored and pv.slots[self.stored - 1] == obj:
                return True
            p.say("That doesn't make sense!")
            return False
        if self.stored == 2:
            p.say("Too many objects specified?")
            return False
        pv.slots[self.stored] = Phrase(self.prep, obj) if self.prep else obj
        self.stored += 1
        return True

    def _word(self, index: int) -> bool:
        p, g, vocab = self.p, self.g, self.vocab
        orph = p.orphan
        word, text = self.tokens[index]
        entry = vocab.words.get(word)

        if self.action is None and word in vocab.verbs:
            orph.verb = None
            self.action = vocab.verbs[word]
            return True
        if (
            (self.action is None or (self.action == "WALK" and self.prep is None))
            and word in vocab.directions
            and not (orph.flag and orph.name and word in vocab.words)
        ):
            self.action = "WALK"
            self.pv.verb = "WALK"
            self.pv.direction = vocab.directions[word]
            return True
        if entry is not None and entry.type != "verb":
            if entry.type == "prep":
                return self._preposition(entry.id)
            if entry.type == "adj":
                self.adj = word
                if orph.flag and orph.name:
                    # "Which lamp?" "brass": the orphan's noun goes with the adjective
                    return self._object(index, orph.name)
                return True
            return True  # a buzz word
        if word in vocab.objects:
            return self._object(index, word)
        if not p.quiet:
            if self.action and word in vocab.verbs:
                g.tell("Two verbs in command?")
            else:
                g.state.unknown_words = (list(self.tokens), index)
                g.tell(f"I don't know the word '{text.lower()}'.")
        return False

    def _preposition(self, prep: str) -> bool:
        if self.adj and isinstance(obj := self.p.get_object(self.adj, None), str):
            # the adjective was really a noun: "lamp in ..." typed as "brass in ..."
            self.obj = obj
            if not self.stuff(obj):
                return False
            self.adj = None
            self.prep = prep
        elif not self.prep:
            self.prep = prep
            self.bunch_flag = self.and_flag = False
            self.adj = None
        return True

    def _object(self, index: int, word: str) -> bool:
        """The word names an object: find it, and file it by what came before it."""
        p, g, vocab = self.p, self.g, self.vocab
        orph = p.orphan
        found_it = vocab.objects[word] == IT_OBJECT
        lobj: str | None = None
        if found_it:
            if not g.lit():
                p.say("I can't find 'it' in the dark.")
                return False
            lobj = p.get_it_obj()
            found: Lookup = lobj
        else:
            found = p.get_object(word, self.adj)

        if isinstance(found, str):
            self.obj = found
            if found == EXCEPT_OBJECT:
                last = self.pv.slots[self.stored - 1] if self.stored else None
                marker = BUNCH_BITS.get(last) if isinstance(last, str) else None
                if marker is None:
                    p.say("That doesn't make sense!")
                    return False
                g.set_bit(BUNCH_OBJECT, marker)
                self.and_loc = self.stored - 1
                self.pv.slots[self.and_loc] = BUNCH_OBJECT
                self.and_flag = self.bunch_flag = True
            elif self.and_flag and self.stored:
                if not self.bunch_flag:
                    self.and_loc = self.stored - 1
                    previous = self.pv.slots[self.and_loc]
                    if isinstance(previous, str):
                        self.bunch.append(previous)
                self.bunch.append(found)
                self.adj = None
                self.bunch_flag = True
            elif self.prep == "OF":
                self.prep = None
                if self.pv.slots[0] != found:
                    p.say("That doesn't make sense!")
                    return False
            elif self.stuff(found):
                self.prep = None
            else:
                return False
        else:
            last_obj = self.pv.slots[self.stored - 1] if self.stored else None
            if orph.name and isinstance(last_obj, str) and p.this_it(word, last_obj, None, False):
                pass  # "Which lamp?" "lamp": the same object again
            else:
                self._explain_failure(index, word, found, lobj)
                return False
        self.adj = None
        return True

    def _explain_failure(self, index: int, word: str, found: Lookup, lobj: str | None) -> None:
        """Say why the object could not be found, or ask which one is meant."""
        p, g = self.p, self.g
        text = self.tokens[index][1]
        orph = p.orphan
        if found is None:
            if p.quiet:
                return
            if g.lit():
                if lobj:
                    g.tell(f"I can't see any {p.name_of(lobj)} here.")
                elif index == 0:
                    g.tell("I can't see that" + " here.")
                else:
                    adjective = f"{self.tokens[index - 1][1].lower()} " if self.adj else ""
                    g.tell(f"I can't see any {adjective}{text.lower()} here.")
                p.set_orphan(False)
            else:
                g.tell("It is too dark in here to see.")
        elif found is UNREACHABLE:
            vehicle = g.state.vehicle
            if vehicle is not None:
                p.say(f"I can't reach that from inside the {p.name_of(vehicle)}.")
            p.set_orphan(False)
        else:
            action = self.action or (orph.verb if orph.flag else None)
            p.set_orphan(True, action, self.pv.slots[0], self.prep, word)
            ask = f" should I {p.vocab.verb_strings[action].lower()}?" if action else "?"
            p.say(f"Which {text.lower()}{ask}")
