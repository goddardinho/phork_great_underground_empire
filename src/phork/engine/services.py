"""What the game needs from the outside world: somewhere to keep files (saves and scripts)
and a way to ask the player a question in the middle of a command.

The engine itself never touches the disk or the terminal. `Game` is given a `FileStore` and,
optionally, a `Reader`; the command line gives it a directory and `input()`, tests give it a
dictionary and a list of answers.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

SCRIPT_FILE = "ZORK.SCRIPT"


def printable(text: str) -> str:
    """Text that came from a file, safe to print: the control characters other than the new line
    and the tab are dropped, so a file cannot send escape sequences to the player's terminal."""
    return "".join(c for c in text if c in "\n\t" or not (c < " " or "\x7f" <= c <= "\x9f"))


class EndOfInput(Exception):
    """The player's input has run out (the end of a file, a closed terminal)."""


# Called with the text printed so far (ending with the question); returns what the player typed.
Reader = Callable[[str], str]


class FileStore(Protocol):
    def write(self, name: str, text: str) -> bool: ...

    def append(self, name: str, text: str) -> bool: ...

    def read(self, name: str) -> str | None: ...


class MemoryStore:
    """Files kept in a dictionary: the default, and what the tests use."""

    def __init__(self) -> None:
        self.files: dict[str, str] = {}

    def write(self, name: str, text: str) -> bool:
        self.files[name] = text
        return True

    def append(self, name: str, text: str) -> bool:
        self.files[name] = self.files.get(name, "") + text
        return True

    def read(self, name: str) -> str | None:
        return self.files.get(name)


class DirectoryStore:
    """Files in a directory on disk. A name may not leave the directory."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def _path(self, name: str) -> Path | None:
        try:
            path = (self.directory / name).resolve()
        except (OSError, ValueError):  # a name with a NUL in it, a loop of links
            return None
        return path if path.parent == self.directory.resolve() else None

    def write(self, name: str, text: str) -> bool:
        return self._put(name, text, "w")

    def append(self, name: str, text: str) -> bool:
        return self._put(name, text, "a")

    def _put(self, name: str, text: str, mode: str) -> bool:
        path = self._path(name)
        if path is None:
            return False
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            with path.open(mode, encoding="utf-8") as handle:
                handle.write(text)
        except OSError:
            return False
        return True

    def read(self, name: str) -> str | None:
        path = self._path(name)
        try:
            return path.read_text(encoding="utf-8") if path is not None else None
        except (OSError, ValueError):  # unreadable, or not UTF-8
            return None
