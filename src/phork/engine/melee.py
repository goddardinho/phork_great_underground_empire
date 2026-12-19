"""Fighting: the port of melee.mud, with the attack verbs of act1.mud (KILLER, ATTACKER,
SWINGER) and DIAGNOSE. Importing this module registers them and the fight demon.

A blow is decided by comparing strengths (`fight_strength` for the player, the villain's
OSTRENGTH for a villain) and rolling on the tables in `world.melee`; the outcome picks one of
the remarks of the weapon or villain, in which PRES fills in the names. The player's wounds
are `State.strength` (zero or negative) and heal one point per CURE-WAIT moves (CURE-CLOCK).

The routines that decide how each villain behaves (the troll's, the thief's, the cyclops') are
not ported: the fight demon asks them through `Game.perform`, which raises MissingAction.
"""

from __future__ import annotations

from phork.engine.death import jigs_up
from phork.engine.game import Game
from phork.engine.parser import Command, Parser
from phork.engine.registry import MissingAction, daemon, object_action, verb
from phork.model import PLAYER, Placeholder, room_holder

# MSETG in melee.mud: the outcomes of a blow
MISSED = 0
UNCONSCIOUS = 1
KILLED = 2
LIGHT_WOUND = 3
SERIOUS_WOUND = 4
STAGGER = 5
LOSE_WEAPON = 6
HESITATE = 7
SITTING_DUCK = 8
OUTCOMES = {
    "MISSED": MISSED,
    "UNCONSCIOUS": UNCONSCIOUS,
    "KILLED": KILLED,
    "LIGHT-WOUND": LIGHT_WOUND,
    "SERIOUS-WOUND": SERIOUS_WOUND,
    "STAGGER": STAGGER,
    "LOSE-WEAPON": LOSE_WEAPON,
    "HESITATE": HESITATE,
    "SITTING-DUCK": SITTING_DUCK,
}

STRENGTH_MAX = 7  # <SETG STRENGTH-MAX 7>: the player's strength at full score
STRENGTH_MIN = 2  # <SETG STRENGTH-MIN 2>: and with no score at all
CURE_WAIT = 30  # <SETG CURE-WAIT 30>: moves for one point of a wound to heal
CURE_EVENT = "CURIN"
WINNER_OBJECT = "#####"  # the player as an object: attacking it is suicide

# BLOW returns FALSE to stop a round of blows. Where the source's bare <RETURN> gives T (which is
# neither FALSE nor UNCONSCIOUS) the port returns MISSED, which the callers treat the same way.
Blow = int | None


def fight_strength(game: Game, adjust: bool = True) -> int:
    """FIGHT-STRENGTH: stronger the higher the score; wounds count when `adjust`."""
    fraction = game.state.score / game.score_max
    strength = STRENGTH_MIN + int(0.5 + (STRENGTH_MAX - STRENGTH_MIN) * fraction)
    return strength + game.state.strength if adjust else strength


def villain_strength(game: Game, villain: str) -> int:
    """VILLAIN-STRENGTH: a villain's strength, less when the weapon in the player's hand is the
    one that works best against it (BEST-WEAPONS)."""
    strength = game.state.ostrength.get(villain, game.int_prop(villain, "OSTRENGTH"))
    if strength >= 0:
        if villain == "THIEF" and game.flag("THIEF-ENGROSSED"):
            strength = min(strength, 2)
            game.set_flag("THIEF-ENGROSSED", False)
        weapon = game.cmd.prsi if game.cmd is not None else None
        if weapon is not None and game.bit(weapon, "WEAPONBIT"):
            for best_villain, best_weapon, reduction in game.world.melee.best_weapons:
                if best_villain == villain and best_weapon == weapon:
                    strength = max(1, strength - reduction)
                    break
    return strength


def winning(game: Game, villain: str) -> bool:
    """WINNING?: is the villain ahead of the player? (a chance, used by the villains' routines)"""
    ahead = game.state.ostrength.get(villain, 0) - fight_strength(game)
    if ahead > 3:
        return game.prob(90, 100)
    if ahead > 0:
        return game.prob(75, 85)
    if ahead == 0:
        return game.prob(50, 30)
    if game.state.ostrength.get(villain, 0) > 1:
        return game.prob(25)
    return game.prob(10, 0)


def pres(
    game: Game, remarks: str, outcome: int, attacker: str, defender: str, weapon: str | None
) -> None:
    """PRES: print one of the remarks for the outcome, chosen at random, then end the line."""
    groups = game.world.melee.messages[remarks]
    alternatives = groups[outcome]
    for part in alternatives[game.rng.randrange(len(alternatives))]:
        if isinstance(part, Placeholder):
            if part.name == "A":
                game.tell(attacker, end="")
            elif part.name == "D":
                game.tell(defender, end="")
            elif weapon:
                game.tell(weapon, end="")
        else:
            game.tell(part, end="")
    game.tell("")


def blow(game: Game, villain: str, hero: bool, remarks: str, out: int | None) -> Blow:
    """BLOW: one blow. `hero` is true when the player strikes the villain (with the weapon whose
    remarks are given), false when the villain strikes the player. `out` is set while the player
    lies unconscious. Returns the outcome, or None when the fight must stop."""
    state = game.state
    name = game.obj(villain).name
    if hero:
        game.set_bit(villain, "FIGHTBIT")
        if state.staggered:
            game.tell(
                "You are still recovering from that last blow, so your attack is\nineffective."
            )
            state.staggered = False
            return MISSED
        attack = max(1, fight_strength(game))
        defense = original = villain_strength(game, villain)
        if defense == 0:
            if villain == WINNER_OBJECT:
                jigs_up(game, "Well, you really did it that time.  Is suicide painless?")
                return MISSED
            game.tell(f"Attacking the {name} is pointless.")
            return MISSED
        held = game.contents_of(f"O:{villain}")
        weapon = held[0] if held else None
    else:
        state.parse_cont = None
        state.staggered = False
        if game.bit(villain, "STAGGERED"):
            game.tell(f"The {name} slowly regains his feet.")
            game.clear_bit(villain, "STAGGERED")
            return MISSED
        attack = villain_strength(game, villain)
        defense = fight_strength(game)
        if defense <= 0:
            return MISSED
        original = fight_strength(game, adjust=False)
        found = Parser(game).fwim(frozenset({"WEAPONBIT"}), game.contents_of(PLAYER), True)
        weapon = found if isinstance(found, str) else None

    if defense < 0:
        if hero:
            game.tell(f"The unconscious {name} cannot defend himself:  He dies.")
        outcome = KILLED
    else:
        results = game.world.melee.results
        if defense == 1:
            attack = min(attack, 3)
            table = results["DEF1-RES"][attack - 1]
        elif defense == 2:
            attack = min(attack, 4)
            table = results["DEF2-RES"][attack - 1]
        else:
            attack = max(-2, min(2, attack - defense))
            table = results["DEF3-RES"][attack + 2]
        outcome = OUTCOMES[table[game.rng.randrange(9)]]
        if out is not None:
            outcome = HESITATE if outcome == STAGGER else SITTING_DUCK
        if outcome == STAGGER and weapon and game.prob(25, 10 if hero else 50):
            outcome = LOSE_WEAPON
        weapon_name = game.obj(weapon).name if weapon else None
        pres(
            game,
            remarks,
            outcome,
            "Adventurer" if hero else name,
            name if hero else "Adventurer",
            weapon_name,
        )

    if outcome in (MISSED, HESITATE):
        pass
    elif outcome == UNCONSCIOUS:
        if hero:
            defense = -defense
    elif outcome in (KILLED, SITTING_DUCK):
        defense = 0
    elif outcome == LIGHT_WOUND:
        defense = max(0, defense - 1)
    elif outcome == SERIOUS_WOUND:
        defense = max(0, defense - 2)
    elif outcome == STAGGER:
        if hero:
            game.set_bit(villain, "STAGGERED")
        else:
            state.staggered = True
    elif outcome == LOSE_WEAPON and weapon:
        game.remove(weapon)
        game.insert(weapon, room_holder(state.location))
        if not hero:
            spare = Parser(game).fwim(frozenset({"WEAPONBIT"}), game.contents_of(PLAYER), True)
            if isinstance(spare, str):
                game.tell(f"Fortunately, you still have a {game.obj(spare).name}.")
    else:
        raise RuntimeError(f"melee: no such outcome {outcome} (hero={hero})")

    if not hero:
        state.strength = -10000 if defense == 0 else defense - original
        if defense - original < 0:
            game.clock_enable(CURE_EVENT)
            state.clocks[CURE_EVENT].tick = CURE_WAIT
        if fight_strength(game) <= 0:
            state.strength = 1 - fight_strength(game, adjust=False)
            jigs_up(
                game,
                "It appears that that last blow was too much for you.  I'm afraid you\nare dead.",
            )
            return None
        return outcome

    state.ostrength[villain] = defense
    action = game.obj(villain).action
    if defense == 0:
        game.clear_bit(villain, "FIGHTBIT")
        game.tell(
            f"Almost as soon as the {name} breathes his last breath, a cloud\n"
            "of sinister black fog envelops him, and when the fog lifts, the\n"
            "carcass has disappeared.",
            end="",
        )
        game.remove(villain)
        if action:
            game.perform(action, "DEAD!")
        game.tell("")
    elif outcome == UNCONSCIOUS and action:
        game.perform(action, "OUT!")
    return outcome


# ---- the fight demon --------------------------------------------------------------------


@daemon
def fighting(game: Game) -> bool:
    """FIGHTING: every turn, villains in the room that are fighting (or decide to start) strike
    the player; villains that were left behind calm down and wake up. True when a fight went
    on, which ends a WAIT."""
    state = game.state
    if not game.parse_won or game.flag("DEAD"):
        return False
    here = f"R:{state.location}"
    opponents: list[str | None] = []
    fight = False
    for villain in game.world.melee.villains:
        action = game.obj(villain).action
        strength = state.ostrength.get(villain, 0)
        opponents.append(None)
        if game.holder_of(villain) == here:
            if villain == "THIEF" and game.flag("THIEF-ENGROSSED"):
                game.set_flag("THIEF-ENGROSSED", False)
            elif strength < 0:
                waiting = state.villain_probs[villain]
                if waiting != 0 and game.prob(waiting, (waiting + 100) // 2):
                    state.ostrength[villain] = -strength
                    state.villain_probs[villain] = 0
                    if action:
                        game.perform(action, "IN!")
                else:
                    state.villain_probs[villain] = waiting + 10
            elif game.bit(villain, "FIGHTBIT"):
                fight = True
                opponents[-1] = villain
            elif action and game.perform(action, "1ST?"):
                fight = True
                game.set_bit(villain, "FIGHTBIT")
                state.parse_cont = None
                opponents[-1] = villain
        else:
            if game.bit(villain, "FIGHTBIT") and action:
                game.perform(action, "FGHT?")
            if villain == "THIEF":
                game.set_flag("THIEF-ENGROSSED", False)
            state.staggered = False
            game.clear_bit(villain, "STAGGERED")
            game.clear_bit(villain, "FIGHTBIT")
            if strength < 0:
                state.ostrength[villain] = -strength
                if action:
                    game.perform(action, "IN!")
    if not fight:
        return False
    game.clock_int(CURE_EVENT)
    out: int | None = None
    while True:
        stopped = False
        for opponent in opponents:
            if opponent is None:
                continue
            villain_action = game.obj(opponent).action
            if villain_action and game.perform(villain_action, "FGHT?"):
                continue
            result = blow(game, opponent, False, remarks_of(game, opponent), out)
            if result is None:
                stopped = True
                break
            if result == UNCONSCIOUS:
                out = 2 + game.rng.randrange(3)
        if stopped or out is None:
            return True
        out -= 1
        if out == 0:
            return True


def remarks_of(game: Game, weapon_or_villain: str) -> str:
    """OFMSGS: the name of the table of remarks an object carries."""
    value = game.prop(weapon_or_villain, "OFMSGS")
    if not (isinstance(value, dict) and "ref" in value):
        raise MissingAction(f"fight remarks (OFMSGS) of {weapon_or_villain}")
    return str(value["ref"])


@object_action("CURE-CLOCK")
def cure_clock(game: Game, cmd: Command) -> bool:
    """CURE-CLOCK: a wound heals by one point; the clock runs on while any is left."""
    state = game.state
    if state.strength > 0:
        state.strength = 0
    elif state.strength < 0:
        state.strength += 1
    if state.strength < 0:
        state.clocks[CURE_EVENT].tick = CURE_WAIT
    else:
        game.clock_disable(CURE_EVENT)
    return True


@verb("DIAGN")
def diagnose(game: Game, cmd: Command) -> bool:
    """DIAGNOSE"""
    state = game.state
    wound = -state.strength if state.clocks[CURE_EVENT].enabled else 0
    survive = fight_strength(game, adjust=False) + state.strength
    if wound == 0:
        game.tell("You are in perfect health.")
    elif wound == 1:
        game.tell("You have a light wound,", end="")
    elif wound == 2:
        game.tell("You have a serious wound,", end="")
    elif wound == 3:
        game.tell("You have several wounds,", end="")
    else:
        game.tell("You have serious wounds,", end="")
    if wound != 0:
        moves = CURE_WAIT * (wound - 1) + state.clocks[CURE_EVENT].tick
        game.tell(" which will be cured after ", end="")
        game.tell(f"{moves}", end="")
        game.tell(" moves.")
    if survive == 0:
        game.tell("You are at death's door.")
    elif survive == 1:
        game.tell("You can be killed by one more light wound.")
    elif survive == 2:
        game.tell("You can be killed by a serious wound.")
    elif survive == 3:
        game.tell("You can survive one serious wound.")
    elif survive > 3:
        game.tell("You are strong enough to take several wounds.")
    if state.deaths != 0:
        game.tell("You have been killed " + ("once." if state.deaths == 1 else "twice."))
        return True
    return False  # with no deaths the last COND has no value


# ---- the verbs that start a fight -------------------------------------------------------


def killer(game: Game, cmd: Command, word: str = "kill") -> bool:
    """KILLER: `word` is how the verb is named in the replies (ATTACKER says "attack")."""
    if game.object_action(cmd):
        return True
    prso, prsi = cmd.prso, cmd.prsi
    if prso is None:
        game.tell(f"There is nothing here to {word}.")
    elif not game.bit(prso, "VILLAIN"):
        if not game.bit(prso, "VICBIT"):
            game.tell(f"I've known strange people, but fighting a {game.obj(prso).name}?")
    elif prsi is None:
        game.tell(f"Trying to {word}", end="")
        game.tell(f" a {game.obj(prso).name} with your bare hands is suicidal.")
    elif not game.bit(prsi, "WEAPONBIT"):
        game.tell(f"Trying to {word}", end="")
        game.tell(f" a {game.obj(prso).name} with a ", end="")
        game.tell(f"{game.obj(prsi).name} is suicidal.")
    else:
        blow(game, prso, True, remarks_of(game, prsi), None)
    return True


@verb("KILL")
def kill(game: Game, cmd: Command) -> bool:
    return killer(game, cmd)


@verb("ATTAC")
def attacker(game: Game, cmd: Command) -> bool:
    """ATTACKER"""
    return killer(game, cmd, "attack")


@verb("SWING")
def swinger(game: Game, cmd: Command) -> bool:
    """SWINGER: swinging a weapon at a villain is attacking the villain with it."""
    return game.perform_verb("ATTAC", cmd.prsi, cmd.prso)
