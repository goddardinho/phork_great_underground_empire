"""Extract the parser vocabulary and the syntax of every verb from dung.mud.

`python -m phork.ingest.world` writes the result.

The original keeps four tables of words (oblists): typed verbs (ACTIONS-POBL), directions,
everything else (WORDS-POBL: prepositions, adjectives, buzz words and the verb ids that
syntaxes name) and object names. Words are compared on their first five letters. Loading
dung.mud fills the tables one form at a time and a later insertion replaces an earlier
one, so the forms are replayed here in file order to get the same final tables.

A verb's syntaxes come from its ADD-ACTION form (see MAKE-ACTION in makstr.mud):

    [objspec "prep" objspec ["VERB-ID" ROUTINE] DRIVER FLIP]

where an objspec is OBJ, NROBJ or a list `(object-bits [fwim-bits] REACH ROBJS AOBJS ...)`.
"""

from __future__ import annotations

from phork.ingest.common import IngestError, Json
from phork.ingest.mdl import Atom, Form, Gref, Seq, Tagged, Value, read_all

ACTION_HEADS = {"ADD-ACTION", "SADD-ACTION", "1ADD-ACTION", "1NRADD-ACTION"}
DIRECTION_PLACEHOLDER = "#!#!#"
WORD_LENGTH = 5
CODE_FORMS = {"DEFINE", "DEFMAC", "FUNCTION"}
# What the OBJ and NROBJ shorthands stand for: (-1 REACH ROBJS AOBJS) and (-1 ROBJS AOBJS)
OBJ_WORDS = ("REACH", "ROBJS", "AOBJS")
NROBJ_WORDS = ("ROBJS", "AOBJS")


def _strings(form: Form, what: str) -> list[str]:
    words = list(form.items[1:])
    if not all(isinstance(w, str) for w in words):
        raise IngestError(f"{what}: expected only strings, got {form!r}")
    return [str(w) for w in words]


def _bits(value: Value) -> list[str] | None:
    """A flag expression as a list of flag names; None stands for -1 (any flag at all)."""
    if value == -1:
        return None
    if value == 0:
        return []
    if isinstance(value, Gref):
        return [value.name]
    if isinstance(value, Form) and value.head == "+":
        names: list[str] = []
        for item in value.items[1:]:
            part = _bits(item)
            if part is None:
                raise IngestError(f"-1 inside a flag sum: {value!r}")
            names += part
        return names
    raise IngestError(f"unrecognised flag expression {value!r}")


def _is_fix(value: Value) -> bool:
    return isinstance(value, (int, Gref, Form))


def _objspec(items: tuple[Value, ...], prep: str | None) -> Json:
    """MAKE-ACTION's reading of one objspec list."""
    first = items[0]
    if len(items) > 1 and _is_fix(items[1]):
        bits, fwim = _bits(first), _bits(items[1])
    else:
        bits, fwim = None, _bits(first)
    words = {i.name for i in items if isinstance(i, Atom)}
    if Atom("=") in items:
        bits = fwim
    return {
        "prep": prep,
        "bits": bits,
        "fwim": fwim,
        "hand": "AOBJS" in words,
        "room": "ROBJS" in words,
        "reach": "REACH" in words,
        "try": bool(words & {"TRY", "TAKE"}),
        "have": bool(words & {"HAVE", "TAKE"}),
    }


def _empty_spec() -> Json:
    """EVARG: the slot of a syntax that takes no object."""
    return {
        "prep": None,
        "bits": [],
        "fwim": [],
        "hand": False,
        "room": False,
        "reach": False,
        "try": False,
        "have": False,
    }


class _Tables:
    """The oblists, filled as dung.mud is read."""

    def __init__(self) -> None:
        self.actions: dict[str, str] = {}  # typed verb word -> action name
        self.display: dict[str, str] = {}  # action name -> "Attack"
        self.syntaxes: dict[str, list[Json]] = {}  # action name -> syntaxes
        self.directions: dict[str, str] = {}
        self.words: dict[str, Json] = {}  # word -> {"type": ..., "id": ...}
        self.objects: dict[str, str] = {}  # object name -> id of the first object using it
        self.routines: dict[str, str] = {}  # verb id -> routine, the first one named wins

    def find_prep(self, word: str) -> str:
        entry = self.words.get(word)
        if entry is None:
            self.words[word] = {"type": "prep", "id": word}
            return word
        if entry["type"] != "prep":
            raise IngestError(f"{word} is used as a preposition but is a {entry['type']}")
        return str(entry["id"])

    def find_verb(self, word: str, routine: str) -> str:
        entry = self.words.get(word)
        if entry is None:
            self.words[word] = {"type": "verb", "id": word}
        elif entry["type"] != "verb":
            raise IngestError(f"{word} is used as a verb id but is a {entry['type']}")
        self.routines.setdefault(word, routine)
        return word

    def add_action(self, name: str, display: str, specs: list[Value]) -> None:
        syntaxes: list[Json] = []
        prep: str | None = None
        for spec in specs:
            if not isinstance(spec, Seq):
                raise IngestError(f"{name}: a syntax must be a vector, got {spec!r}")
            syntax: Json = {"verb": None, "driver": False, "flip": False}
            slots: list[Json] = []
            for item in spec.items:
                if isinstance(item, str):
                    prep = self.find_prep(item[:WORD_LENGTH].upper())
                elif isinstance(item, Atom) and item.name in {"OBJ", "NROBJ"}:
                    words = OBJ_WORDS if item.name == "OBJ" else NROBJ_WORDS
                    slots.append(_objspec((-1, *(Atom(w) for w in words)), prep))
                    prep = None
                elif isinstance(item, Seq) and item.items and isinstance(item.items[0], str):
                    routine = item.items[1] if len(item.items) > 1 else None
                    if not isinstance(routine, Atom):
                        raise IngestError(f"{name}: bad verb vector {item!r}")
                    syntax["verb"] = self.find_verb(item.items[0].upper(), routine.name)
                elif isinstance(item, Seq):
                    slots.append(_objspec(item.items, prep))
                    prep = None
                elif isinstance(item, Atom) and item.name == "DRIVER":
                    syntax["driver"] = True
                elif isinstance(item, Atom) and item.name == "FLIP":
                    syntax["flip"] = True
                else:
                    raise IngestError(f"{name}: unrecognised syntax item {item!r}")
            if len(slots) > 2 or syntax["verb"] is None:
                raise IngestError(f"{name}: malformed syntax {spec!r}")
            slots += [_empty_spec()] * (2 - len(slots))
            syntax["direct"], syntax["indirect"] = slots
            syntaxes.append(syntax)
        self.actions[name] = name
        self.display[name] = display
        self.syntaxes[name] = syntaxes

    def add_object(self, form: Form) -> None:
        args = list(form.items[1:])
        if form.head == "GOBJECT":
            args = args[1:]
        if not (len(args) > 1 and isinstance(args[0], Seq) and isinstance(args[1], Seq)):
            raise IngestError(f"malformed {form.head}: {form!r}")
        names = [str(n)[:WORD_LENGTH].upper() for n in args[0].items]
        # GET-OBJ binds the object's id to it even if another object once used that word.
        self.objects[names[0]] = names[0]
        for name in names[1:]:
            self.objects.setdefault(name, names[0])
        for adjective in args[1].items:
            word = str(adjective)[:WORD_LENGTH].upper()
            self.words[word] = {"type": "adj", "id": word}


def _replay(form: Value, tables: _Tables) -> None:
    if not isinstance(form, Form) or form.head in CODE_FORMS:
        return
    head = form.head
    if head in ACTION_HEADS and isinstance(form.items[1], str):
        name = form.items[1]
        if head == "ADD-ACTION":
            display, specs = form.items[2], list(form.items[3:])
        elif head == "SADD-ACTION":
            display, specs = "", [Seq((Seq((name, form.items[2])),))]
        else:
            kind = Atom("OBJ" if head == "1ADD-ACTION" else "NROBJ")
            display, specs = form.items[2], [Seq((kind, Seq((name, form.items[3]))))]
        if not isinstance(display, str):
            raise IngestError(f"{name}: expected a display string, got {display!r}")
        tables.add_action(name, display, specs)
    elif head == "VSYNONYM":
        canonical, *synonyms = _strings(form, "VSYNONYM")
        if canonical in tables.actions:
            tables.actions.update({word: tables.actions[canonical] for word in synonyms})
    elif head == "ADD-DIRECTIONS":
        names = [w for w in _strings(form, "ADD-DIRECTIONS") if w != DIRECTION_PLACEHOLDER]
        tables.directions.update({name: name for name in names})
    elif head == "DSYNONYM":
        canonical, *synonyms = _strings(form, "DSYNONYM")
        if canonical in tables.directions:
            tables.directions.update({word: tables.directions[canonical] for word in synonyms})
    elif head == "ADD-BUZZ":
        for word in _strings(form, "ADD-BUZZ"):
            tables.words[word] = {"type": "buzz", "id": word}
    elif head == "ADD-ZORK":
        word_kind = form.items[1]
        if not isinstance(word_kind, Atom):
            raise IngestError(f"ADD-ZORK: bad word type {word_kind!r}")
        for word in _strings(Form(form.items[1:]), "ADD-ZORK"):
            tables.words[word] = {"type": word_kind.name.lower(), "id": word}
    elif head == "SYNONYM":
        canonical, *synonyms = _strings(form, "SYNONYM")
        if canonical in tables.words:
            tables.words.update({word: dict(tables.words[canonical]) for word in synonyms})
    elif head in {"OBJECT", "GOBJECT"}:
        for arg in form.items[1:]:
            _replay_nested(arg, tables)
        tables.add_object(form)
    elif head == "GET-OBJ" and isinstance(form.items[1], str):
        word = form.items[1][:WORD_LENGTH].upper()
        tables.objects.setdefault(word, word)
    else:
        for item in form.items[1:]:
            _replay_nested(item, tables)


def _replay_nested(value: Value, tables: _Tables) -> None:
    """Rooms and objects mention other objects with <GET-OBJ "ID">, which creates them."""
    if isinstance(value, Seq):
        for item in value.items:
            _replay_nested(item, tables)
    elif isinstance(value, Tagged):
        _replay_nested(value.value, tables)
    elif isinstance(value, Form):
        _replay(value, tables)


def extract_vocabulary(source: str) -> Json:
    tables = _Tables()
    for form in read_all(source):
        _replay(form, tables)
    # dung.mud makes the BUNCH verb by hand: <PINSERT "BUNCH" ,WORDS-POBL ...>
    tables.words["BUNCH"] = {"type": "verb", "id": "BUNCH"}
    return {
        "verbs": dict(sorted(tables.actions.items())),
        "verb_strings": dict(sorted(tables.display.items())),
        "directions": dict(sorted(tables.directions.items())),
        "words": dict(sorted(tables.words.items())),
        "objects": dict(sorted(tables.objects.items())),
        "syntax": {name: tables.syntaxes[name] for name in sorted(tables.syntaxes)},
        "verb_routines": dict(sorted(tables.routines.items())),
    }
