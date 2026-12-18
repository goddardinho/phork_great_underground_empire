"""A small reader for the subset of MDL syntax used by the Zork source.

It turns text into nested Python values and attaches no meaning to them:

    "text"     -> str
    42         -> int
    NAME       -> Atom("NAME")
    ,NAME      -> Gref("NAME")      (global value reference)
    <A B C>    -> Form([Atom A, Atom B, Atom C])
    (A B C)    -> Seq([...])        (MDL list)
    ![A B C!]  -> Seq([...])        (uvector; `[A B C]` is a vector, also a Seq)
    #TYPE val  -> Tagged("TYPE", val)

`;` comments (which discard the following form) are skipped.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

DELIMITERS = '<>()[]"; \t\r\n'


@dataclass(frozen=True)
class Atom:
    name: str


@dataclass(frozen=True)
class Gref:
    name: str


@dataclass(frozen=True)
class Form:
    items: tuple[Value, ...]

    @property
    def head(self) -> str | None:
        first = self.items[0] if self.items else None
        return first.name if isinstance(first, Atom) else None


@dataclass(frozen=True)
class Seq:
    items: tuple[Value, ...]


@dataclass(frozen=True)
class Tagged:
    tag: str
    value: Value


Value = str | int | Atom | Gref | Form | Seq | Tagged

CLOSERS = {">": "<", ")": "(", "]": "["}
_NUMBER = re.compile(r"-?\d+$")


class MdlSyntaxError(ValueError):
    pass


class _Reader:
    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0

    def _skip_blanks(self) -> None:
        text = self.text
        while self.pos < len(text):
            ch = text[self.pos]
            if ch in " \t\r\n":
                self.pos += 1
            elif ch == "\\" and (self.pos + 1 >= len(text) or text[self.pos + 1] in " \t\r\n"):
                self.pos += 1  # a lone backslash is a page break
            elif ch == ";":
                self.pos += 1
                self.read()  # a comment discards the next form
            else:
                break

    def at_end(self) -> bool:
        self._skip_blanks()
        return self.pos >= len(self.text)

    def _read_string(self) -> str:
        out: list[str] = []
        self.pos += 1
        text = self.text
        while self.pos < len(text):
            ch = text[self.pos]
            if ch == "\\":
                out.append(text[self.pos + 1])
                self.pos += 2
            elif ch == '"':
                self.pos += 1
                return "".join(out)
            else:
                out.append(ch)
                self.pos += 1
        raise MdlSyntaxError("unterminated string")

    def _read_atom_text(self) -> str:
        text = self.text
        start = self.pos
        while self.pos < len(text) and text[self.pos] not in DELIMITERS:
            self.pos += 2 if text[self.pos] == "\\" else 1
        return text[start : self.pos]

    def _read_until(self, closer: str) -> tuple[Value, ...]:
        items: list[Value] = []
        while True:
            self._skip_blanks()
            if self.pos >= len(self.text):
                raise MdlSyntaxError(f"missing {closer!r}")
            if self.text[self.pos] == closer:
                self.pos += 1
                return tuple(items)
            items.append(self.read())

    def read(self) -> Value:
        self._skip_blanks()
        if self.pos >= len(self.text):
            raise MdlSyntaxError("unexpected end of input")
        ch = self.text[self.pos]
        if ch == '"':
            return self._read_string()
        if ch == "<":
            self.pos += 1
            return Form(self._read_until(">"))
        if ch == "(":
            self.pos += 1
            return Seq(self._read_until(")"))
        if ch == "[":
            self.pos += 1
            return Seq(self._read_until("]"))
        if ch == "!" and self.text[self.pos + 1 : self.pos + 2] == "[":
            # a uvector, ![ ... !]: the closing marker is read as a lone `!` atom
            self.pos += 2
            items = self._read_until("]")
            return Seq(items[:-1] if items and items[-1] == Atom("!") else items)
        if ch in ">)]":
            raise MdlSyntaxError(f"unexpected {ch!r} at offset {self.pos}")
        if ch == ",":
            self.pos += 1
            return Gref(self._read_atom_text())
        if ch == "#":
            self.pos += 1
            tag = self._read_atom_text()
            return Tagged(tag, self.read())
        if ch == "'":
            self.pos += 1
            return self.read()
        token = self._read_atom_text()
        if not token:
            raise MdlSyntaxError(f"unexpected {ch!r} at offset {self.pos}")
        return int(token) if _NUMBER.match(token) else Atom(token)


def read_all(text: str) -> Iterator[Value]:
    reader = _Reader(text)
    while not reader.at_end():
        yield reader.read()
