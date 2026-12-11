"""Extract the parser vocabulary (verbs, directions, prepositions, buzz words) from dung.mud.

`python -m phork.ingest.world` writes the result.

Words in the source are already truncated to five characters, as the original parser did.
This records only vocabulary; the syntax of each verb (what objects it takes) is a later step.
"""

from __future__ import annotations

from phork.ingest.common import IngestError, Json
from phork.ingest.mdl import Atom, Form, read_all

ACTION_HEADS = {"ADD-ACTION", "SADD-ACTION", "1ADD-ACTION", "1NRADD-ACTION"}
DIRECTION_PLACEHOLDER = "#!#!#"


def _strings(form: Form, what: str) -> list[str]:
    words = list(form.items[1:])
    if not all(isinstance(w, str) for w in words):
        raise IngestError(f"{what}: expected only strings, got {form!r}")
    return [str(w) for w in words]


def extract_vocabulary(source: str) -> Json:
    verbs: dict[str, str] = {}
    verb_strings: dict[str, str] = {}
    directions: dict[str, str] = {}
    prepositions: dict[str, str] = {}
    buzz: list[str] = []
    other_synonyms: list[tuple[str, list[str]]] = []

    for form in read_all(source):
        if not isinstance(form, Form):
            continue
        if form.head in ACTION_HEADS and isinstance(form.items[1], str):
            verbs[form.items[1]] = form.items[1]
            if len(form.items) > 2 and isinstance(form.items[2], str):
                verb_strings[form.items[1]] = form.items[2]
        elif form.head == "VSYNONYM":
            canonical, *synonyms = _strings(form, "VSYNONYM")
            verbs.update({word: canonical for word in synonyms})
            verbs.setdefault(canonical, canonical)
        elif form.head == "ADD-DIRECTIONS":
            names = [w for w in _strings(form, "ADD-DIRECTIONS") if w != DIRECTION_PLACEHOLDER]
            directions.update({name: name for name in names})
        elif form.head == "DSYNONYM":
            canonical, *synonyms = _strings(form, "DSYNONYM")
            directions.update({word: canonical for word in synonyms})
        elif form.head == "ADD-BUZZ":
            buzz += _strings(form, "ADD-BUZZ")
        elif form.head == "ADD-ZORK" and form.items[1] == Atom("PREP"):
            prepositions.update({w: w for w in _strings(Form(form.items[1:]), "ADD-ZORK PREP")})
        elif form.head == "SYNONYM":
            canonical, *synonyms = _strings(form, "SYNONYM")
            other_synonyms.append((canonical, synonyms))

    for canonical, synonyms in other_synonyms:
        target = (
            verbs if canonical in verbs else prepositions if canonical in prepositions else None
        )
        if target is not None:
            target.update({word: canonical for word in synonyms})

    return {
        "verbs": dict(sorted(verbs.items())),
        "verb_strings": dict(sorted(verb_strings.items())),
        "directions": dict(sorted(directions.items())),
        "prepositions": dict(sorted(prepositions.items())),
        "buzz": sorted(buzz),
    }
