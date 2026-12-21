"""The Inquisitor (act4.mud, "The Spanish Inquisition"): the wooden door at the end of the
mirror hallway, the three questions the dungeon master asks through its barred panel, and what
he makes of the answers. Importing this module registers them.

The questions are the eight `ADD-QUESTION`s of dung.mud (a test checks them against the
source). Which three are asked is picked from the player's name and the spell they used to get
here, as the source does (its random generator is seeded with both), but with Python's own
generator, so the choice differs from the original's.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from phork.actions.mirror import look_to
from phork.engine.commands import correct
from phork.engine.game import Game
from phork.engine.parser import Command
from phork.engine.registry import object_action, room_action

NUMS = ("one", "two", "three", "four", "five")
MAX_WRONG = 5


@dataclass(frozen=True)
class Question:
    text: str
    words: tuple[str, ...] = ()  # the answer is one of these words ...
    obj: str | None = None  # ... or an object that is named in full ...
    action: str | None = None  # ... or an action


QUESTIONS = (
    Question(
        "From which room can one enter the robber's hideaway without passing\n"
        "through the cyclops room?",
        words=("TEMPL",),
    ),
    Question(
        "Beside the Temple, to which room is it possible to go from the Altar?",
        words=("FORES",),
    ),
    Question(
        "What is the absolute minimum specified value of the Zork treasures,\nin Zorkmids?",
        words=("30003",),
    ),
    Question("What object is of use in determining the function of the iced cakes?", obj="FLASK"),
    Question("What can be done to the Mirror that is useful?", action="RUB"),
    Question("The taking of which object offends the ghosts?", obj="BONES"),
    Question("What object in the Dungeon is haunted?", obj="RKNIF"),
    Question("In which room is 'Hello, Sailor!' useful?", words=("NONE", "NOWHE")),
)
# INQOBJS: the objects that can be answers, and the knife that is not
ANSWER_OBJECTS = ("KNIFE", "RKNIF", "BONES", "FLASK")


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def _find_answer_object(game: Game, word: str, adjective: str | None) -> str | None:
    """SEARCH-LIST over the objects that can be answers: the one that goes by this name (and
    adjective), unless that is ambiguous."""
    found: str | None = None
    ambiguous = False
    for object_id in ANSWER_OBJECTS:
        obj = game.obj(object_id)
        if not (
            game.bit(object_id, "OVISON")
            and word in obj.names
            and (adjective is None or adjective in obj.adjectives)
        ):
            continue
        if found is None:
            found = object_id
        elif adjective is not None:
            return None
        elif not game.obj(found).adjectives and not obj.adjectives:
            return None
        elif not obj.adjectives:
            found = object_id
        else:
            ambiguous = True
    if ambiguous and found is not None and game.obj(found).adjectives:
        return None
    return found


def is_correct(game: Game, words: list[tuple[str, str]], question: Question) -> bool:
    """CORRECT?: an answer in words is compared to the list; one that names an object or an
    action is looked for word by word (adjectives narrow down which object)."""
    if question.words:
        return correct(game, words, question.words)
    vocabulary = game.world.vocabulary
    rest = list(words)
    while rest and (entry := vocabulary.words.get(rest[0][0])) is not None and entry.type == "buzz":
        rest.pop(0)
    adjective: str | None = None
    object_names = {name for o in game.world.objects.values() for name in o.names}
    for word, _ in rest:
        if vocabulary.verbs.get(word) == word:
            return word == question.action
        if (entry := vocabulary.words.get(word)) is not None:
            if entry.type == "adj":
                adjective = word
        elif word in object_names and (found := _find_answer_object(game, word, adjective)):
            return found == question.obj
    return False


def _ask(game: Game, question: Question) -> None:
    game.tell(f"The booming voice asks:\n'{question.text}'")


def start_inquisition(game: Game) -> None:
    """INQSTART: knocking on the door starts the quiz, once."""
    state = game.state
    if game.flag("INQSTART"):
        game.tell(
            "The Dungeonmaster gazes at you impatiently, and says, 'My conditions\n"
            "have been stated, abide by them or depart!'"
        )
        return
    game.clock_int("INQIN", 2, enable=True)
    game.tell(_string(game, "QUIZ-RULES"))
    game.set_flag("INQSTART", True)
    spell = state.spell or "ZORK!"
    seed = sum(map(ord, game.user)) * 100_000 + sum(map(ord, spell))
    state.questions = random.Random(seed).sample(range(len(QUESTIONS)), 3)
    _ask(game, QUESTIONS[state.questions[0]])


@object_action("INQUISITOR")
def inquisitor(game: Game, cmd: Command) -> bool:
    """INQUISITOR: the clock INQIN repeats the question every two moves; an answer is judged."""
    state = game.state
    if cmd.verb == "C-INT":
        _ask(game, QUESTIONS[state.questions[0]])
        game.clock_int("INQIN", 2)
        return True
    if game.flag("INQSTART") and state.nqatt < MAX_WRONG:
        question = QUESTIONS[state.questions[0]]
        if is_correct(game, game.quoted[0], question):
            game.tell("The dungeon master says 'Excellent'.")
            if len(state.questions) == 1:
                game.tell(_string(game, "QUIZ-WIN"))  # the last question stays, as in the source
                game.set_bit("QDOOR", "OPENBIT")
                game.clock_disable("INQIN")
            else:
                state.questions = state.questions[1:]
                state.nqatt = 0
                _ask(game, QUESTIONS[state.questions[0]])
                game.clock_int("INQIN", 2)
        else:
            state.nqatt += 1
            game.tell("The dungeon master says 'You are wrong.", end="")
            if state.nqatt == MAX_WRONG:
                game.tell(_string(game, "INQ-LOSE"))
                game.clock_disable("INQIN")
            else:
                left = NUMS[MAX_WRONG - state.nqatt - 1]
                game.tell(f" You have {left} more chance" + (".'" if state.nqatt == 4 else "s.'"))
        return True
    game.tell("There is no reply.")
    return True


@object_action("WOOD-DOOR")
def wood_door(game: Game, cmd: Command) -> bool:
    """WOOD-DOOR: the wooden door of the end game; knocking is how you ask to be let in."""
    if cmd.verb in ("OPEN", "CLOSE"):
        game.tell("The door won't budge.")
        return True
    if cmd.verb == "KNOCK":
        if game.flag("INQSTART"):
            game.tell("There is no answer.")
        else:
            start_inquisition(game)
        return True
    return False


@room_action("FDOOR-FUNCTION")
def front_door_room(game: Game, verb: str) -> bool:
    """FDOOR-FUNCTION: the dungeon entrance. Going in, the master stops following you."""
    if verb == "GO-IN":
        game.clock_int("FOLIN", 0)
        return True
    if verb == "LOOK":
        look_to(
            game,
            None,
            "MRD",
            "You are in a north-south hallway which ends in a large wooden door.",
            False,
            False,
        )
        panel = game.state.clocks["INQIN"]
        game.tell(
            "The wooden door has a barred panel in it at about head height.  The\n"
            "panel is " + ("open" if panel.enabled and panel.tick != 0 else "closed"),
            end="",
        )
        game.tell(" and the door is " + ("open." if game.bit("QDOOR", "OPENBIT") else "closed."))
        return True
    return False
