"""Verbs that deal with files rather than the dungeon: the help texts, the version, the name of
the save file, and bug and feature reports (rooms.mud, act3.mud). Importing this module
registers them.

The help texts (`MADADV INFO`, `DOC` and `HELP`) were separate files shipped with the game and are
not in the source, so they are read from the file store and "File not found." says so when they
are not there. Reports are appended to `ZORK.BUG`, as the source does on TOPS-20.
"""

from __future__ import annotations

from phork.engine.commands import played_for
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import verb
from phork.engine.services import EndOfInput, printable

BUG_FILE = "ZORK.BUG"
BUFFER = 3000  # <ISTRING 3000>
ALTMODE = "\x1b"
# FLAG-NAMES: the flags a report lists, each as "/" and the first two letters of its name
FLAG_NAMES = (
    "TROLL-FLAG",
    "LOW-TIDE",
    "DOME-FLAG",
    "GLACIER-FLAG",
    "ECHO-FLAG",
    "RIDDLE-FLAG",
    "LLD-FLAG",
    "CYCLOPS-FLAG",
    "MAGIC-FLAG",
    "RAINBOW",
    "GNOME-DOOR",
    "CAROUSEL-FLIP",
    "CAGE-SOLVE",
    "BANK-SOLVE",
    "EGG-SOLVE",
    "SING-SONG",
    "CPSOLVE",
    "PALAN-SOLVE",
    "SLIDE-SOLVE",
)


def file_to_tty(game: Game, name: str) -> None:
    """FILE-TO-TTY: a blank line, the file, up to the first ^C or NUL, and a closing line."""
    text = game.store.read(name)
    if text is None:
        game.tell("File not found.")
        return
    for end in ("\x03", "\x00"):
        text = text.split(end, 1)[0]
    game.tell("")
    game.tell(printable(text))


@verb("INFO")
def info(game: Game, cmd: Command) -> bool:
    file_to_tty(game, "MADADV.INFO")
    return True


@verb("DOC")
def doc(game: Game, cmd: Command) -> bool:
    file_to_tty(game, "MADADV.DOC")
    return True


@verb("HELP")
def help_verb(game: Game, cmd: Command) -> bool:
    file_to_tty(game, "MADADV.HELP")
    return True


@verb("VERSI")
def version(game: Game, cmd: Command) -> bool:
    """VERSION"""
    game.tell(game.version)
    return True


@verb("NAME")
def name(game: Game, cmd: Command) -> bool:
    """SRNAME: the name of the save file. The source reads it from the third word of the line
    (`<7 ,LEXV>`: each word takes three slots), so "name x y" names it Y and a shorter line asks
    for the current name."""
    words = game.state.last_words
    if len(words) >= 3:
        game.save_name = words[2][0]
        game.tell("Ok.")
    else:
        game.tell(game.save_name)
    return True


def read_report(game: Game) -> str | None:
    """READST: the text of a report. It ends at an altmode, or at an empty line (which is also
    what the end of input looks like), and `None` means nothing was written."""
    lines: list[str] = []
    reader = game.reader
    if reader is None:
        return None
    prompt = game.flush()
    while True:
        try:
            line = reader(prompt)
        except EndOfInput:
            break
        prompt = ""
        if ALTMODE in line:
            lines.append(line.split(ALTMODE, 1)[0])
            break
        if not line.strip():
            break
        lines.append(line)
    text = "\n".join(lines)
    return text or None


def stamp(game: Game) -> str:
    """PDSKDATE: the date and the time of day."""
    moment = game.now()
    hour = moment.hour % 12 or 12
    return (
        f" {game.world.strings['MONTHS'][moment.month - 1]} {moment.day} at "
        f"{hour}:{moment.minute:02d}{' PM' if moment.hour >= 12 else ' AM'}"
    )


def report_header(game: Game, feature: bool) -> str:
    """The head of a report, then VERS and RECOUT: who, when, how far, and where."""
    state = game.state
    flags = "".join(f"/{flag[:2]}" for flag in FLAG_NAMES if state.globals.get(flag, False))
    return (
        "\n\n********\t\t"
        + ("FEATURE    REQUEST" if feature else "BUG     REPORT")
        + "\t         **********\n"
        + game.version
        + f"\n\t{game.user}\t{stamp(game)}\n"
        + played_for(game, "Played for ")
        + f"\n{state.score} points, {state.moves} move{'' if state.moves == 1 else 's'}, "
        + f"{state.deaths} death{'' if state.deaths == 1 else 's'}. "
        + f" In {game.room.name}. Griping.\n{flags}\n"
    )


def bugger(game: Game, feature: bool) -> None:
    """BUGGER: ask for the text and append it to the bug file."""
    kind = "Feature" if feature else "Bug"
    game.skip_demons = True  # <SETG BUGFLAG T>: the demons wait while the report is written
    game.tell("Hold on...")
    if not game.store.append(BUG_FILE, ""):
        game.tell("Bug report not possible?")
        return
    game.tell(f"{kind} (terminate with altmode): ")
    text = read_report(game)
    if text is None:
        return
    if len(text) >= BUFFER:
        game.tell("Bug too long?")
        text = text[:BUFFER]
    if not game.store.append(BUG_FILE, f"{report_header(game, feature)}Text:\n{text}\n"):
        game.tell("Bug channel can't be opened??")
        return
    game.tell("Feature recorded.  Feel free." if feature else "Bug recorded.  Thank you.")


@verb("BUG")
def bug(game: Game, cmd: Command) -> bool:
    bugger(game, False)
    return True


@verb("FEATU")
def feature(game: Game, cmd: Command) -> bool:
    """FEECH"""
    bugger(game, True)
    return True
