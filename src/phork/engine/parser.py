"""Command parser: raw text -> Command(verb, direct, prep, indirect).

Vocabulary (verbs, directions, prepositions, buzz words) comes from the source. The
syntax of each verb (which objects it accepts and where to look for them) is not
ingested yet, so only the common shape `VERB [PREP] [NOUN PHRASE] [PREP NOUN PHRASE]`
is understood, plus the small rewrite table below. Words are compared on their first
five letters, as the original parser did.
"""

from __future__ import annotations

from dataclasses import dataclass

from phork.model import Vocabulary

WORD_LENGTH = 5

# (verb, preposition) -> verb, for syntaxes where a preposition selects another verb
# routine. Taken from the ADD-ACTION syntax tables in dung.mud; superseded once those
# tables are ingested.
PREPOSITION_VERBS = {
    ("LOOK", "AT"): "LKAT",
    ("LOOK", "IN"): "LKIN",
    ("LOOK", "WITH"): "LKIN",  # "through" is a synonym of WITH in the vocabulary
    ("LOOK", "UNDER"): "LKUND",
}
# TURN ON/OFF: ON and OFF are particles that the vocabulary does not list as prepositions.
PARTICLE_VERBS = {("TURN", "ON"): "TRNON", ("TURN", "OFF"): "TRNOF"}


@dataclass
class Command:
    verb: str | None = None
    direct: tuple[str, ...] = ()
    prep: str | None = None
    indirect: tuple[str, ...] = ()
    direction: str | None = None
    unknown: str | None = None
    direct_text: str = ""
    indirect_text: str = ""
    # Object ids, filled in by the game once the noun phrases are resolved
    # (PRSO and PRSI in the original).
    prso: str | None = None
    prsi: str | None = None


def _normalise(word: str) -> str:
    return word.strip(".,;:!?\"'").upper()[:WORD_LENGTH]


def parse(line: str, vocab: Vocabulary) -> Command:
    typed = [w for w in line.split() if w.strip(".,;:!?\"'")]
    tokens = [(w.lower(), _normalise(w)) for w in typed]
    tokens = [(raw, tok) for raw, tok in tokens if tok not in vocab.buzz]
    if not tokens:
        return Command()

    first_raw, first = tokens[0]
    rest = tokens[1:]
    if first in vocab.directions and not rest:
        return Command(verb="WALK", direction=vocab.directions[first])

    verb = vocab.verbs.get(first)
    if verb is None:
        return Command(unknown=first_raw)

    if verb == "WALK" and len(rest) == 1 and rest[0][1] in vocab.directions:
        return Command(verb="WALK", direction=vocab.directions[rest[0][1]])

    prep: str | None = None
    split = len(rest)
    for i, (_, tok) in enumerate(rest):
        if tok in vocab.prepositions or (verb, tok) in PARTICLE_VERBS:
            prep, split = tok, i
            break

    direct, indirect = rest[:split], rest[split + 1 :]
    if prep is not None:
        canonical = vocab.prepositions.get(prep, prep)
        rewritten = PREPOSITION_VERBS.get((verb, canonical)) or PARTICLE_VERBS.get((verb, prep))
        if rewritten is not None and not direct:
            verb, prep, direct, indirect = rewritten, None, indirect, []
        else:
            prep = canonical

    return Command(
        verb=verb,
        direct=tuple(tok for _, tok in direct),
        prep=prep,
        indirect=tuple(tok for _, tok in indirect),
        direct_text=" ".join(raw for raw, _ in direct),
        indirect_text=" ".join(raw for raw, _ in indirect),
    )
