from __future__ import annotations

import re
from collections.abc import Callable

import pytest

from phork.engine import Game, registry
from phork.engine.melee import (
    CURE_WAIT,
    OUTCOMES,
    STRENGTH_MAX,
    STRENGTH_MIN,
    fight_strength,
    killer,
    villain_strength,
)
from phork.engine.parser import Command
from phork.engine.registry import MissingAction
from tests.helpers import MDL_DIR, ScriptedRandom, make_game, needs_source

Action = Callable[[Game, Command], bool]


@pytest.fixture(autouse=True)
def calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The troll's and the sword's own routines are not ported. These stand in: the troll does
    not want to fight first (1ST?) and records every verb it is asked about."""
    seen: list[str] = []

    def troll(game: Game, cmd: Command) -> bool:
        seen.append(cmd.verb or "")
        return False

    monkeypatch.setitem(registry.OBJECT_ACTIONS, "TROLL", troll)
    monkeypatch.setitem(registry.OBJECT_ACTIONS, "SWORD", lambda game, cmd: False)
    monkeypatch.setitem(registry.OBJECT_ACTIONS, "CRETIN", lambda game, cmd: False)
    return seen


def arena(rolls: list[int] | None = None, armed: bool = True) -> Game:
    """The living room with a troll in it, and the player holding the sword."""
    game = make_game()
    game.rng = ScriptedRandom(rolls or [])
    game.state.location = "LROOM"
    game.remove("TROLL")  # it starts in the troll room
    game.insert("TROLL", "R:LROOM")
    if armed:
        game.remove("SWORD")
        game.state.contents["PLAYER"] = ["SWORD"]
    return game


def test_strength_grows_with_the_score_and_shrinks_with_wounds() -> None:
    game = make_game()
    assert fight_strength(game) == STRENGTH_MIN
    game.state.score = 308  # half of 616: 2 + int(0.5 + 5 * 0.5)
    assert fight_strength(game) == 5
    game.state.score = 616
    assert fight_strength(game) == STRENGTH_MAX
    game.state.strength = -3
    assert (fight_strength(game), fight_strength(game, adjust=False)) == (4, 7)


def test_the_right_weapon_weakens_a_villain() -> None:
    game = arena()
    assert villain_strength(game, "TROLL") == 2
    game.cmd = Command(verb="ATTAC", prso="TROLL", prsi="SWORD")
    assert villain_strength(game, "TROLL") == 1  # BEST-WEAPONS: the sword takes off 1
    game.cmd = Command(verb="ATTAC", prso="TROLL", prsi="KNIFE")
    assert villain_strength(game, "TROLL") == 2  # but not the knife
    game.state.ostrength["TROLL"] = -2
    game.cmd = Command(verb="ATTAC", prso="TROLL", prsi="SWORD")
    assert villain_strength(game, "TROLL") == -2  # an unconscious villain is left alone


STRIKES_BACK = [0, 0]  # the troll's own roll and remark: it misses, first alternative
TROLL_MISSES = "The troll swings his axe, but it misses."


def test_a_swing_that_misses_is_answered() -> None:
    game = arena([0, 0, *STRIKES_BACK])
    assert game.execute("attack troll with sword") == (
        "Your swing misses the troll by an inch.\n" + TROLL_MISSES
    )
    assert game.bit("TROLL", "FIGHTBIT") and game.state.ostrength["TROLL"] == 1


def test_a_blow_that_kills_removes_the_villain_and_tells_its_routine(calls: list[str]) -> None:
    # DEF1, attack 2: roll 8 of the row that starts one in is KILLED; remark 1 of that group
    game = arena([8, 1])
    out = game.execute("attack troll with sword")
    assert out == (
        "The fatal blow strikes the troll square in the heart:  He dies.\n"
        "Almost as soon as the troll breathes his last breath, a cloud\n"
        "of sinister black fog envelops him, and when the fog lifts, the\n"
        "carcass has disappeared."
    )
    assert game.holder_of("TROLL") is None and game.state.ostrength["TROLL"] == 0
    assert not game.bit("TROLL", "FIGHTBIT") and calls == ["ATTAC", "DEAD!"]


def test_a_knocked_out_villain_is_told_and_then_dies_to_any_blow(calls: list[str]) -> None:
    game = arena([5, 0])  # DEF1 row 1: index 5 is UNCONSCIOUS; knocked-out remark 0
    assert game.execute("attack troll with sword") == (
        "Your sword crashes down, knocking the troll into dreamland."
    )
    assert game.state.ostrength["TROLL"] == -1 and calls == ["ATTAC", "OUT!"]
    game.rng = ScriptedRandom([])
    out = game.execute("attack troll with sword")
    assert out.startswith("The unconscious troll cannot defend himself:  He dies.\nAlmost as soon")
    assert calls == ["ATTAC", "OUT!", "ATTAC", "DEAD!"]


def test_the_player_cannot_attack_while_staggered_or_a_villain_that_cannot_be_hurt() -> None:
    game = arena([*STRIKES_BACK])
    game.state.staggered = True
    assert game.execute("attack troll with sword") == (
        "You are still recovering from that last blow, so your attack is\nineffective.\n"
        + TROLL_MISSES
    )
    assert game.state.staggered is False
    game.state.ostrength["TROLL"] = 0  # (a villain that is dead is gone: no demon to answer)
    game.cmd = Command("ATTAC", "TROLL", "KNIFE")  # the sword would raise a 0 to 1 (BEST-WEAPONS)
    killer(game, game.cmd, "attack")
    assert game.flush().endswith("Attacking the troll is pointless.\n")


def test_attacking_yourself_is_fatal() -> None:
    game = arena()
    out = game.execute("attack me with sword")
    assert out.startswith("Well, you really did it that time.  Is suicide painless?")
    assert game.state.deaths == 1


def test_swinging_a_weapon_is_attacking_with_it() -> None:
    game = arena([0, 1, *STRIKES_BACK])
    assert game.execute("swing sword at troll") == (
        "A mighty blow, but it misses the troll by a mile.\n" + TROLL_MISSES
    )


def test_the_killer_routine_scolds_the_wrong_targets() -> None:
    game = arena()
    cases = (
        (Command("KILL", None, None), "kill", "There is nothing here to kill."),
        (
            Command("ATTAC", "MAILB", None),
            "attack",
            "I've known strange people, but fighting a mailbox?",
        ),
        (
            Command("KILL", "TROLL", None),
            "kill",
            "Trying to kill a troll with your bare hands is suicidal.",
        ),
        (
            Command("ATTAC", "TROLL", "LAMP"),
            "attack",
            "Trying to attack a troll with a lamp is suicidal.",
        ),
    )
    for cmd, word, expected in cases:
        game.cmd = cmd
        killer(game, cmd, word)
        assert game.flush() == expected + "\n"


def test_a_villain_that_is_fighting_strikes_every_turn() -> None:
    game = arena([0, 0], armed=False)
    game.set_bit("TROLL", "FIGHTBIT")
    out = game.execute("wait" if "WAIT" in registry.VERBS else "inventory")
    assert out.endswith("The troll swings his axe, but it misses.")
    assert game.state.strength == 0


def test_a_villain_that_wants_to_fight_starts_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(registry.OBJECT_ACTIONS, "TROLL", lambda game, cmd: cmd.verb == "1ST?")
    game = arena([0, 0], armed=False)
    game.state.parse_cont = [("LOOK", "look")]
    out = game.execute("inventory")
    assert out.endswith("The troll swings his axe, but it misses.")
    assert game.bit("TROLL", "FIGHTBIT")


def test_a_wound_slows_you_heals_and_is_diagnosed() -> None:
    # DEF2B (attack 2): index 5 is LIGHT-WOUND; remark 0 of that group
    game = arena([5, 0], armed=False)
    game.set_bit("TROLL", "FIGHTBIT")
    out = game.execute("inventory")
    assert out.endswith("The axe gets you right in the side.  Ouch!")
    assert game.state.strength == -1
    game.remove("TROLL")  # it goes away, and the wound heals as the moves pass
    assert game.state.clocks["CURIN"].enabled and game.state.clocks["CURIN"].tick == CURE_WAIT
    assert game.execute("diagnose") == (
        "You have a light wound, which will be cured after 30 moves.\n"
        "You can be killed by one more light wound."
    )
    for _ in range(CURE_WAIT):
        game.execute("look")
    assert game.state.strength == 0 and not game.state.clocks["CURIN"].enabled
    assert game.execute("diagnose") == (
        "You are in perfect health.\nYou can be killed by a serious wound."
    )


def test_a_killing_blow_ends_the_player() -> None:
    game = arena([8, 0], armed=False)  # troll strength 3: DEF2B shifted by one, index 8 is KILLED
    game.state.ostrength["TROLL"] = 3
    game.set_bit("TROLL", "FIGHTBIT")
    out = game.execute("inventory")
    assert "The troll lands a killing blow.  You are dead." in out
    assert "It appears that that last blow was too much for you.  I'm afraid you\nare dead." in out
    assert game.state.deaths == 1 and game.state.location == "LLD1"
    assert game.state.strength == -1  # the wound the player died of, as 1 - FIGHT-STRENGTH
    assert game.execute("diagnose") == "You are dead."


def test_knocked_out_the_player_is_a_sitting_duck() -> None:
    # UNCONSCIOUS (index 7 at strength 3), its remark, how long it lasts (2), then the next blow
    game = arena([7, 0, 0, 0, 0], armed=False)
    game.state.ostrength["TROLL"] = 3
    game.set_bit("TROLL", "FIGHTBIT")
    out = game.execute("inventory")
    assert "The flat of the troll's axe hits you delicately on the head, knocking\nyou out." in out
    assert "Conquering his fears, the troll puts you to death." in out
    assert game.state.deaths == 1


def test_a_villain_that_is_out_wakes_up_in_time(calls: list[str]) -> None:
    game = arena([0], armed=False)
    game.state.ostrength["TROLL"] = -2
    game.state.villain_probs["TROLL"] = 50
    game.execute("look")
    assert game.state.ostrength["TROLL"] == 2 and calls == ["IN!"]
    assert game.state.villain_probs["TROLL"] == 0
    game.state.ostrength["TROLL"] = -2
    game.state.villain_probs["TROLL"] = 0  # not yet: the chance grows by ten each turn
    game.execute("look")
    assert game.state.ostrength["TROLL"] == -2 and game.state.villain_probs["TROLL"] == 10


def test_a_villain_left_behind_calms_down(calls: list[str]) -> None:
    game = arena([], armed=False)
    game.remove("TROLL")
    game.insert("TROLL", "R:KITCH")
    game.set_bit("TROLL", "FIGHTBIT")
    game.set_bit("TROLL", "STAGGERED")
    game.state.staggered = True
    game.execute("look")
    assert not game.bit("TROLL", "FIGHTBIT") and not game.bit("TROLL", "STAGGERED")
    assert game.state.staggered is False and calls == ["FGHT?"]


def test_the_dead_are_not_fought_and_nothing_fights_without_a_command() -> None:
    game = arena(armed=False)
    game.set_bit("TROLL", "FIGHTBIT")
    game.set_flag("DEAD", True)
    assert game.execute("look").count("troll swings") == 0


def test_an_unported_villain_routine_stops_the_fight_loudly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delitem(registry.OBJECT_ACTIONS, "TROLL")
    game = arena(armed=False)
    with pytest.raises(MissingAction, match="TROLL"):
        game.execute("look")


def test_a_heavy_wound_lowers_what_can_be_carried() -> None:
    game = make_game()
    game.state.strength = -10000
    assert game.execute("open mailbox") == "Opening the mailbox reveals a leaflet."
    assert game.execute("take leaflet") == (
        "Your load is too heavy.  You will have to leave something behind."
    )


@needs_source
def test_constants_match_melee_mud() -> None:
    text = (MDL_DIR / "melee.mud").read_text(encoding="utf-8")
    for name, value in OUTCOMES.items():
        assert re.search(rf"<MSETG {re.escape(name)} {value}>", text), name
    for name, value in (
        ("STRENGTH-MAX", STRENGTH_MAX),
        ("STRENGTH-MIN", STRENGTH_MIN),
        ("CURE-WAIT", CURE_WAIT),
    ):
        assert f"<SETG {name} {value}>" in text, name
