from __future__ import annotations

from phork.engine import Game
from phork.engine.parser import Command, Parser, lex
from phork.model import PLAYER, State
from tests.helpers import make_game


def parsed(game: Game, line: str) -> Command | None:
    """Parse a line without running its verb."""
    cmd = Command()
    return cmd if Parser(game).eparse(lex(line)[0], cmd) else None


def words(line: str) -> list[str]:
    return [word for word, _ in lex(line)[0]]


def test_lex_keeps_five_letters_and_what_was_typed() -> None:
    assert lex("Examine the Mailbox")[0] == [
        ("EXAMI", "Examine"),
        ("THE", "the"),
        ("MAILB", "Mailbox"),
    ]


def test_lex_turns_commas_and_dots_into_and_and_then() -> None:
    assert words("take lamp, sword. look") == ["TAKE", "LAMP", "AND", "SWORD", "THEN", "LOOK"]
    assert words(",,take x ,") == ["AND", "TAKE", "X"]  # doubled ones collapse, trailing goes
    assert words("take a,. b") == ["TAKE", "A", "AND", "B"]


def test_lex_stops_at_quotes_and_semicolons_and_truncates_long_input() -> None:
    assert words("say hello; ignored") == ["SAY", "HELLO"]
    assert words("look at what's here") == ["LOOK", "AT"]
    assert lex("?")[0] == [("HELP", "?")]
    tokens, note = lex(" ".join(["go"] * 40))
    assert len(tokens) == 29 and note is not None and note.startswith("Input ignored: 'go")


def test_a_lone_direction_walks() -> None:
    game = make_game()
    assert game.execute("n").startswith("North of House")
    assert game.state.location == "NHOUS"
    assert game.execute("go east").startswith("Behind House")


def test_object_not_here_and_unknown_words() -> None:
    game = make_game()
    assert game.execute("take lamp") == "I can't see any lamp here."
    assert game.execute("lamp") == "I can't see that here."
    assert game.execute("take foo bar") == "Two verbs in command?"
    assert game.execute("the") == "Huh?"
    assert game.execute("brass") == "I can't see any brass here."
    assert game.execute("take lampp") == "I don't know the word 'lampp'."


def test_missing_object_is_guessed_when_only_one_fits() -> None:
    game = make_game()
    game.state.location = "KITCH"
    game.remove("ADVER")
    game.state.contents[PLAYER] = ["ADVER"]
    # nothing else here can be read, so "read" means the leaflet
    assert game.execute("read") == str(game.prop("ADVER", "OREAD"))


def test_missing_object_is_asked_for_and_the_answer_completes_the_command() -> None:
    game = make_game()
    assert game.execute("open") == "Open what?"
    assert game.execute("mailbox") == "Opening the mailbox reveals a leaflet."
    assert game.state.orphan.flag is False
    assert game.execute("put") == "Put what?"
    assert game.state.orphan.flag is True and game.state.orphan.verb == "PUT"


def test_an_orphaned_preposition_is_remembered_with_the_object() -> None:
    game = make_game()
    game.execute("open mailbox")
    game.execute("take leaflet")
    # PUT has its object but not the place; the answer "mailbox" supplies "in the mailbox"
    assert game.execute("put leaflet") == "in what?"
    assert game.state.orphan.prep == "IN" and game.state.orphan.slot1 == "ADVER"
    assert game.execute("mailbox") == "Done."
    cmd = game.cmd
    assert cmd is not None and (cmd.verb, cmd.prso, cmd.prsi) == ("PUT", "ADVER", "MAILB")


def test_ambiguous_noun_asks_which_and_an_adjective_answers() -> None:
    game = make_game()
    game.state.location = "LROOM"
    game.insert("BLAMP", "R:LROOM")  # a second lamp, with the same adjective BRASS
    assert game.execute("take lamp") == "Which lamp should I take?"
    assert game.execute("brass") == "Which brass should I take?"  # fits both lamps
    assert game.execute("broke") == "Taken."
    assert game.holder_of("BLAMP") == PLAYER and game.holder_of("LAMP") == "R:LROOM"


def test_again_oops_it_and_then() -> None:
    game = make_game()
    assert game.execute("again") == "Beg pardon?"
    assert game.execute("open mailbxo") == "Opening the mailbox reveals a leaflet."  # five letters
    assert game.execute("again") == "It is already open."
    assert game.execute("take lampp") == "I don't know the word 'lampp'."
    assert game.execute("oops leaflet") == "Taken."
    assert game.execute("examine it") != ""  # it: the leaflet
    assert game.execute("drop it. take it") == "Dropped.\nTaken."


def test_syntax_picks_the_verb_id_and_the_objects() -> None:
    game = make_game()
    game.state.location = "KITCH"
    for line, verb, prso in (
        ("look at sack", "LKAT", "SBAG"),
        ("pick up bottle", "TAKE", "BOTTL"),
        ("l", "LOOK", None),
        ("open bottle", "OPEN", "BOTTL"),
        ("examine the glass bottle", "EXAMI", "BOTTL"),
    ):
        cmd = parsed(game, line)
        assert cmd is not None and (cmd.verb, cmd.prso) == (verb, prso), line


def test_a_noun_that_is_also_an_adjective_is_found_either_way() -> None:
    game = make_game()
    game.state.location = "KITCH"
    game.insert("JADE", "R:KITCH")
    # "jade" is the figurine's adjective as well as a name; alone it is taken as the noun
    for line in ("take jade", "take the jade figurine", "take jade figurine"):
        cmd = parsed(game, line)
        assert cmd is not None and cmd.prso == "JADE", line
    # GLASS is only an adjective of the bottle
    assert game.execute("take glass") == "I can't see any glass here."


def test_lists_and_all_are_recognised_by_the_parser() -> None:
    game = make_game()
    game.state.location = "KITCH"
    cmd = Command()
    assert Parser(game).eparse(lex("take sack and bottle")[0], cmd)
    assert (cmd.verb, cmd.prso, game.bunch) == ("BUNCH", "*BUN*", ["SBAG", "BOTTL"])
    assert game.bunch_verb == "TAKE"
    assert Parser(game).eparse(lex("take all")[0], cmd) and (cmd.verb, cmd.prso) == (
        "TAKE",
        "EVERY",
    )
    assert game.execute("look at all") == "Multiple inputs cannot be used with 'LKAT'."


def test_blank_and_comment_lines_do_nothing() -> None:
    game = make_game()
    assert game.execute("   ") == "" and game.execute("; a comment") == ""
    assert game.state.moves == 0


def test_a_command_that_says_nothing_prints_nothing_happens() -> None:
    game = make_game()
    registry_verbs = __import__("phork.engine.registry", fromlist=["VERBS"]).VERBS
    registry_verbs["WAIT"] = lambda g, c: True
    try:
        assert game.execute("wait") == "Nothing happens."
    finally:
        del registry_verbs["WAIT"]


def test_parser_state_survives_a_save_round_trip() -> None:
    game: Game = make_game()
    game.execute("open")
    game.execute("take lampp")
    game.execute("open mailbox. look")
    restored = State.from_dict(game.state.to_dict())
    assert restored == game.state
