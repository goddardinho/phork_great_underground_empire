"""Table-driven command parser: raw text -> Command(verb, direct, prep, indirect)."""

from __future__ import annotations

from dataclasses import dataclass

DIRECTIONS = {
    "n": "north", "north": "north", "s": "south", "south": "south",
    "e": "east", "east": "east", "w": "west", "west": "west",
    "u": "up", "up": "up", "d": "down", "down": "down",
}  # fmt: skip

VERB_SYNONYMS = {
    "l": "look", "look": "look",
    "x": "examine", "examine": "examine", "inspect": "examine",
    "i": "inventory", "inventory": "inventory",
    "take": "take", "get": "take", "grab": "take",
    "drop": "drop",
    "go": "go", "walk": "go",
    "quit": "quit", "q": "quit",
}  # fmt: skip

PREPOSITIONS = {"in", "on", "with", "to", "from", "at", "into", "under"}
ARTICLES = {"a", "an", "the"}


@dataclass(frozen=True)
class Command:
    verb: str | None
    direct: str | None = None
    prep: str | None = None
    indirect: str | None = None
    raw: str = ""


def parse(line: str) -> Command:
    words = [w for w in line.lower().split() if w not in ARTICLES]
    if not words:
        return Command(verb=None, raw=line)

    head, rest = words[0], words[1:]
    if head in DIRECTIONS and not rest:
        return Command(verb="go", direct=DIRECTIONS[head], raw=line)
    verb = VERB_SYNONYMS.get(head)
    if verb is None:
        return Command(verb=None, direct=head, raw=line)

    if verb == "go" and rest and rest[0] in DIRECTIONS:
        return Command(verb="go", direct=DIRECTIONS[rest[0]], raw=line)

    for i, word in enumerate(rest):
        if word in PREPOSITIONS:
            direct = " ".join(rest[:i]) or None
            indirect = " ".join(rest[i + 1 :]) or None
            return Command(verb=verb, direct=direct, prep=word, indirect=indirect, raw=line)
    return Command(verb=verb, direct=" ".join(rest) or None, raw=line)
