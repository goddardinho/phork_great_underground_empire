"""Small verbs: greetings and exclamations, the fiddling verbs (kick, wave, rub, push, ...), tying,
shaking, waiting, and the commands that change how rooms are described. Importing this module
registers them.

Most are a few lines of the source (act1.mud, act2.mud, act3.mud, rooms.mud) and say little more
than a message. Where a routine begins with OBJECT-ACTION, the object's own routine gets the first
chance, so an object whose routine is not ported still stops the verb with MissingAction.
"""

from __future__ import annotations

from phork.actions.vehicles import balloon_burn
from phork.engine import registry
from phork.engine.death import jigs_up
from phork.engine.describe import room_info
from phork.engine.game import Game
from phork.engine.melee import blow, fighting, remarks_of
from phork.engine.parser import Command, Parser
from phork.engine.registry import MissingAction, verb
from phork.engine.verbs import walk
from phork.model import PLAYER, room_holder

# ---- greetings and exclamations ---------------------------------------------------------


def _name(game: Game, object_id: str) -> str:
    return game.name(object_id)


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


@verb("HELLO")
def hello(game: Game, cmd: Command) -> bool:
    """HELLO"""
    prso = cmd.prso
    if prso is None:
        game.tell(game.pick_one("HELLOS"))
    elif prso == "SAILO":
        game.state.hellos += 1
        if game.state.hellos % 20 == 0:
            game.tell("You seem to be repeating yourself.")
        elif game.state.hellos % 10 == 0:
            game.tell("I think that phrase is getting a bit worn out.")
        else:
            game.tell("Nothing happens here.")
    elif prso == "AVIAT":
        game.tell("Here, nothing happens.")
    elif game.object_action(cmd):
        pass
    elif game.bit(prso, "VILLAIN"):
        game.tell(f"The {_name(game, prso)} bows his head to you in greeting.")
    else:
        game.tell(f"I think that only schizophrenics say 'Hello' to a {_name(game, prso)}.")
    return True


@verb("JUMP")
def leaper(game: Game, cmd: Command) -> bool:
    """LEAPER: jumping where there is a way down is fatal."""
    prso = cmd.prso
    here = game.room
    if prso is not None:
        if prso in game.contents_of(room_holder(here.id)):
            if game.bit(prso, "VILLAIN"):
                game.tell(f"The {_name(game, prso)} is too big to jump over.")
            else:
                game.tell(game.pick_one("WHEEEEE"))
        else:
            game.tell("That would be a good trick.")
    elif (down := here.exits.get("DOWN")) is not None:
        # only a blocked exit is fatal: the source tests `<NOT <CXFLAG ...>>` of a conditional
        # exit, but CXFLAG is the flag's atom, which is never false
        if down.kind == "blocked":
            return jigs_up(game, game.pick_one("JUMPLOSS"))
        return False
    else:
        game.tell(game.pick_one("WHEEEEE"))
    return True


@verb("SKIP")
def skipper(game: Game, cmd: Command) -> bool:
    game.tell(game.pick_one("WHEEEEE"))
    return True


@verb("YELL")
def yell(game: Game, cmd: Command) -> bool:
    game.tell("Aaaarrrrrrrrgggggggggggggghhhhhhhhhhhhhh!")
    return True


@verb("CURSE")
def curses(game: Game, cmd: Command) -> bool:
    game.tell(game.pick_one("OFFENDED"))
    return True


@verb("PRAY")
def prayer(game: Game, cmd: Command) -> bool:
    """PRAYER: the altar sends you to the forest; elsewhere prayers are not heard."""
    if game.state.location == "TEMP2" and game.goto("FORE1"):
        room_info(game, 3)
    else:
        game.tell("If you pray enough, your prayers may be answered.")
    return True


@verb("FOO")
def jargon(game: Game, cmd: Command) -> bool:
    game.tell("Well, FOO, BAR, and BLETCH to you too!")
    return True


@verb("PLUGH")
def advent(game: Game, cmd: Command) -> bool:
    game.tell("A hollow voice says 'Cretin'")
    return True


@verb("WIN")
def win(game: Game, cmd: Command) -> bool:
    game.tell("Naturally!")
    return True


@verb("ZORK")
def zork(game: Game, cmd: Command) -> bool:
    game.tell("At your service!")
    return True


@verb("FROBO")
def frobozz(game: Game, cmd: Command) -> bool:
    game.tell("The FROBOZZ Corporation created, owns, and operates this dungeon.")
    return True


@verb("MUMBL")
def mumbler(game: Game, cmd: Command) -> bool:
    game.tell("You'll have to speak up if you expect me to hear you!")
    return True


@verb("REPEN")
def repent(game: Game, cmd: Command) -> bool:
    game.tell("It could very well be too late!")
    return True


@verb("CHOMP")
def chomp(game: Game, cmd: Command) -> bool:
    game.tell("I don't know how to do that.  I win in all cases!")
    return True


@verb("BACK")
def backer(game: Game, cmd: Command) -> bool:
    game.tell(_string(game, "BACKSTR"))
    return True


@verb("OOPS")
def oops(game: Game, cmd: Command) -> bool:
    game.tell("You haven't made any spelling mistakes....lately.")
    return True


@verb("ODYSS")
def sinbad(game: Game, cmd: Command) -> bool:
    """SINBAD: the name that drives the cyclops away."""
    if game.state.location == "CYCLO" and "CYCLO" in game.contents_of("R:CYCLO"):
        game.set_flag("CYCLOPS-FLAG", True)
        game.tell(
            "The cyclops, hearing the name of his father's deadly nemesis, flees the room\n"
            "by knocking down the wall on the north of the room."
        )
        game.set_flag("MAGIC-FLAG", True)
        game.clear_bit("CYCLO", "FIGHTBIT")
        game.remove("CYCLO")
    else:
        game.tell("Wasn't he a sailor?")
    return True


@verb("GERON")
def geronimo(game: Game, cmd: Command) -> bool:
    if game.state.vehicle == "BARRE":
        return jigs_up(game, _string(game, "OVER-FALLS-STR"))
    game.tell("Wasn't he an Indian?")
    return True


@verb("SWIM")
def swimmer(game: Game, cmd: Command) -> bool:
    if game.room_bit(game.state.location, "RFILLBIT"):
        game.tell("Swimming is not allowed in this dungeon.")
    else:
        game.tell(game.pick_one("SWIMYUKS"))
    return True


@verb("LEAVE")
def leave(game: Game, cmd: Command) -> bool:
    """LEAVE: the same as walking out."""
    cmd.verb, cmd.direction = "WALK", "EXIT"
    return walk(game, cmd)


@verb("MAKE", "WISH")
def maker(game: Game, cmd: Command) -> bool:
    """MAKER (and WISHER, which makes a wish): only wishing does anything."""
    if cmd.verb == "WISH" or cmd.prso == "WISH":
        here = game.state.location
        in_room = game.contents_of(room_holder(here))
        coins = "BAGCO" if "BAGCO" in in_room else "COIN"
        if here == "BWELL" and coins in in_room:
            game.tell(
                "A whispering voice replies: 'Water makes the bucket go'.\n"
                "Unfortunately, wishing makes the coins go...."
            )
            game.remove(coins)
        else:
            game.tell("No one is listening.")
        return True
    return False  # making anything else says nothing


# ---- waiting ----------------------------------------------------------------------------


@verb("WAIT")
def wait(game: Game, cmd: Command) -> bool:
    """WAIT: three turns pass, unless something happens in one of them."""
    game.tell("Time passes...")
    for _ in range(3):
        if game.clock_demon() or fighting(game):
            break
    return True


# ---- fiddling with things ---------------------------------------------------------------


def hack_hack(game: Game, cmd: Command, start: str) -> bool:
    """HACK-HACK: "Kicking a lamp is not very interesting." and its kind."""
    if game.object_action(cmd):
        return True
    assert cmd.prso is not None
    game.tell(start + _name(game, cmd.prso) + game.pick_one("HO-HUM"))
    return True


def _object(cmd: Command) -> str:
    if cmd.prso is None:
        raise MissingAction(f"{cmd.verb} without an object")
    return cmd.prso


@verb("KICK")
def kicker(game: Game, cmd: Command) -> bool:
    return hack_hack(game, cmd, "Kicking a ")


@verb("WAVE")
def waver(game: Game, cmd: Command) -> bool:
    return hack_hack(game, cmd, "Waving a ")


@verb("RAISE", "LOWER")
def raise_lower(game: Game, cmd: Command) -> bool:
    return hack_hack(game, cmd, "Playing in this way with a ")


@verb("RUB")
def rubber(game: Game, cmd: Command) -> bool:
    return hack_hack(game, cmd, "Fiddling with a ")


@verb("PUSH")
def pusher(game: Game, cmd: Command) -> bool:
    if game.object_action(cmd):
        return True
    return hack_hack(game, cmd, "Pushing the ")


@verb("MUNG", "POKE")
def munger(game: Game, cmd: Command) -> bool:
    """MUNGER: destroying or poking things; a villain is fought with a weapon."""
    prso, prsi = _object(cmd), cmd.prsi
    name = _name(game, prso)
    if not game.bit(prso, "VILLAIN"):
        return hack_hack(game, cmd, "Trying to destroy a ")
    if prsi is None:
        game.tell(f"Trying to destroy a {name} with your bare hands is suicidal.")
    elif game.object_action(cmd):
        pass
    elif game.bit(prsi, "WEAPONBIT"):
        blow(game, prso, True, remarks_of(game, prsi), None)
    else:
        game.tell(f"Trying to destroy a {name} with a ", end="")
        game.tell(f"{_name(game, prsi)} is quite self-destructive.")
    return True


@verb("SHAKE")
def shaker(game: Game, cmd: Command) -> bool:
    """SHAKER"""
    prso = _object(cmd)
    inside = game.contents_of(f"O:{prso}")
    if game.object_action(cmd):
        pass
    elif game.bit(prso, "VILLAIN"):
        game.tell("This seems to have no effect.")
    elif not game.bit(prso, "TAKEBIT"):
        game.tell("You can't take it; thus, you can't shake it!")
    elif not game.bit(prso, "OPENBIT") and inside:
        game.tell(f"It sounds like there is something inside the {_name(game, prso)}.")
    elif game.bit(prso, "OPENBIT") and inside:
        for oid in list(inside):
            game.remove(oid)
            game.insert(oid, room_holder(game.state.location))
        game.tell("All of the objects spill onto the floor.")
    else:
        return False  # nothing to say: the COND has no value, so no room action
    return True


@verb("KNOCK")
def knock(game: Game, cmd: Command) -> bool:
    prso = _object(cmd)
    if game.object_action(cmd):
        return True
    if "DOOR" in game.obj(prso).names:
        game.tell("I don't think that anybody's home.")
    else:
        game.tell(f"Why knock on a {_name(game, prso)}?")
    return True


@verb("SQUEE")
def squeezer(game: Game, cmd: Command) -> bool:
    prso = _object(cmd)
    if game.object_action(cmd):
        return True
    if game.bit(prso, "VILLAIN"):
        game.tell(f"The {_name(game, prso)} does not understand this.")
    else:
        game.tell("How singularly useless.")
    return True


@verb("SMELL")
def smeller(game: Game, cmd: Command) -> bool:
    game.tell(f"It smells like a {_name(game, _object(cmd))}.")
    return True


@verb("PLUG")
def plugger(game: Game, cmd: Command) -> bool:
    if not game.object_action(cmd):
        game.tell("This has no effect.")
    return True


@verb("MELT")
def melter(game: Game, cmd: Command) -> bool:
    if not game.object_action(cmd):
        game.tell(f"I'm not sure that a {_name(game, _object(cmd))} can be melted.")
    return True


@verb("WAKE")
def alarm(game: Game, cmd: Command) -> bool:
    """ALARM"""
    prso = _object(cmd)
    if game.bit(prso, "SLEEPBIT"):
        return game.object_action(cmd)
    game.tell(f"The {_name(game, prso)} isn't sleeping.")
    return True


@verb("EXORC")
def exorcise(game: Game, cmd: Command) -> bool:
    """EXORCISE: the ceremony itself is in the room action of the Entrance to Hades."""
    game.object_action(cmd)
    return True


@verb("RING")
def ring(game: Game, cmd: Command) -> bool:
    if game.object_action(cmd):
        return True
    if cmd.prso == "BELL":
        game.tell("Ding, dong.")
    else:
        game.tell("How, exactly, can I ring that?")
    return True


# ---- tying ------------------------------------------------------------------------------


@verb("UNTIE")
def untie(game: Game, cmd: Command) -> bool:
    if game.object_action(cmd):
        return True
    if game.bit(_object(cmd), "TIEBIT"):
        game.tell("I don't think so.")
    else:
        game.tell("This cannot be tied, so it cannot be untied!")
    return True


@verb("TIE")
def tie(game: Game, cmd: Command) -> bool:
    prso = _object(cmd)
    if not game.bit(prso, "TIEBIT"):
        game.tell("How can you tie that to anything.")
    elif game.object_action(cmd):
        pass
    elif cmd.prsi == "#####":
        game.tell("You can't tie the rope to yourself.")
    else:
        game.tell(f"You can't tie the {_name(game, prso)} to that.")
    return True


@verb("TIEUP")
def tie_up(game: Game, cmd: Command) -> bool:
    prso = _object(cmd)
    if cmd.prsi is None or not game.bit(cmd.prsi, "TIEBIT"):
        game.tell("You could certainly never tie it with that!")
    elif game.bit(prso, "VILLAIN"):
        game.tell(f"The {_name(game, prso)} struggles and you cannot tie him up.")
    else:
        game.tell(f"Why would you tie up a {_name(game, prso)}?")
    return True


# ---- fire -------------------------------------------------------------------------------


def hackable(game: Game, object_id: str) -> bool:
    """HACKABLE?: can the object be reached by name, in the vehicle or the room?"""
    vehicle = game.state.vehicle
    objects = (
        game.contents_of(f"O:{vehicle}")
        if vehicle is not None
        else game.contents_of(room_holder(game.state.location))
    )
    return isinstance(Parser(game).search_list(object_id, objects, None), str)


@verb("BURN")
def burner(game: Game, cmd: Command) -> bool:
    """BURNER: burning something with something that is on fire."""
    prso, prsi = _object(cmd), cmd.prsi
    if prsi is None:
        raise MissingAction("BURN without an indirect object")
    if all(game.bit(prsi, flag) for flag in ("FLAMEBIT", "LIGHTBIT", "ONBIT")):
        if game.object_action(cmd):
            pass
        elif game.holder_of(prso) == "O:RECEP":
            balloon_burn(game, cmd)
        elif game.bit(prso, "BURNBIT"):
            if prso in game.contents_of(PLAYER):
                game.tell(f"The {_name(game, prso)} catches fire.")
                game.remove(prso)
                return jigs_up(game, "Unfortunately, you were holding it at the time.")
            if hackable(game, prso):
                game.tell(f"The {_name(game, prso)} catches fire and is consumed.")
                game.remove(prso)
            else:
                game.tell("You don't have that.")
        else:
            game.tell(f"I don't think you can burn a {_name(game, prso)}.")
    else:
        game.tell(f"With a {_name(game, prsi)}??!?")
    return True


# ---- how rooms are described ------------------------------------------------------------


@verb("BRIEF")
def brief(game: Game, cmd: Command) -> bool:
    game.set_flag("BRIEF", True)
    game.set_flag("SUPER-BRIEF", False)
    game.tell("Brief descriptions.")
    return True


@verb("VERBO")
def verbose(game: Game, cmd: Command) -> bool:
    game.set_flag("BRIEF", False)
    game.set_flag("SUPER-BRIEF", False)
    game.tell("Maximum verbosity.")
    return True


@verb("SUPER")
def super_brief(game: Game, cmd: Command) -> bool:
    game.set_flag("SUPER-BRIEF", True)
    game.tell("No long descriptions.")
    return True


@verb("NOOBJ")
def no_obj_hack(game: Game, cmd: Command) -> bool:
    hidden = not game.flag("NO-OBJ-PRINT")
    game.set_flag("NO-OBJ-PRINT", hidden)
    game.tell("Don't print objects." if hidden else "Print objects.")
    return True


@verb("RNAME")
def room_name(game: Game, cmd: Command) -> bool:
    game.tell(game.room.name)
    return True


@verb("ROOM")
def room_room(game: Game, cmd: Command) -> bool:
    return room_info(game, 2)


@verb("OBJEC")
def room_obj(game: Game, cmd: Command) -> bool:
    room_info(game, 1)
    if not game.told:
        game.tell("I see no objects here.")
        return True
    return False  # the COND has no value when something was listed, so no room action runs


# ---- time -------------------------------------------------------------------------------


def played_for(game: Game, intro: str) -> str:
    """PLAY-TIME: the time played in hours, minutes and seconds, after `intro`."""
    seconds = int(game.state.played)
    text = intro
    hours = seconds // 3600
    if hours > 0:
        text += f"{hours} hour{'' if hours == 1 else 's'}, "
    minutes = (seconds // 60) % 60
    if minutes > 0:
        text += f"{minutes} minute{'' if minutes == 1 else 's'}, and "
    secs = seconds % 60
    return text + f"{secs} second{'' if secs == 1 else 's'}."


@verb("TIME")
def play_time(game: Game, cmd: Command) -> bool:
    """PLAY-TIME: how long the game has been played, in hours, minutes and seconds."""
    game.tell(played_for(game, "You have been playing ZORK for "))
    return True


# ---- verbs that need a particular object or place ---------------------------------------


@verb("PTUND")
def put_under(game: Game, cmd: Command) -> bool:
    """PUT-UNDER"""
    if game.object_action(cmd):
        return True
    if cmd.prsi is not None and "DOOR" in game.obj(cmd.prsi).names:
        game.tell("There's not enough room under this door.")
    else:
        game.tell("You can't do that.")
    return True


@verb("WIND")
def wind(game: Game, cmd: Command) -> bool:
    """WIND"""
    if not game.object_action(cmd):
        game.tell(f"You cannot wind up a {_name(game, _object(cmd))}.")
    return True


RIDDLE_ROOM = "RIDDL"
END_GAME_DOOR = "FDOOR"


def correct(game: Game, words: list[tuple[str, str]], answers: tuple[str, ...]) -> bool:
    """CORRECT? for a list of strings: leave out the buzz words (a, the, is, ...) and compare
    the first word that is left."""
    vocabulary = game.world.vocabulary
    rest = list(words)
    while rest and (entry := vocabulary.words.get(rest[0][0])) is not None and entry.type == "buzz":
        rest.pop(0)
    return bool(rest) and rest[0][0] in answers


@verb("ANSWE")
def answer(game: Game, cmd: Command) -> bool:
    """ANSWER: only the riddle (and the end game's questions) listens. The answer is what was
    typed in quotes, which the parser leaves alone."""
    if game.state.location == RIDDLE_ROOM and not game.flag("RIDDLE-FLAG"):
        quoted, after = game.quoted
        if after:
            game.state.parse_cont = after
        if correct(game, quoted, ("WELL",)):
            game.set_flag("RIDDLE-FLAG", True)
            game.tell("There is a clap of thunder and the east door opens.")
        else:
            return False  # a wrong answer says nothing
    elif game.state.location == END_GAME_DOOR and game.flag("END-GAME"):
        inquisitor = registry.OBJECT_ACTIONS.get("INQUISITOR")
        if inquisitor is None:
            raise MissingAction("the Inquisitor's questions (INQUISITOR)")
        inquisitor(game, cmd)
    else:
        game.tell("No one seems to be listening.")
    return True


@verb("PLAY")
def play(game: Game, cmd: Command) -> bool:
    """PLAY: only the violin and the villains have anything to say about it. (The source calls
    JIGS-UP with the pieces of a TELL, which would fail in MDL; the pieces are joined here, with
    the missing space it has.)"""
    prso = _object(cmd)
    if prso == "STRAD":
        if cmd.prsi is not None and game.bit(cmd.prsi, "WEAPONBIT"):
            game.tell("Very good. The violin is now worthless.")
            game.state.otval[prso] = 0
        else:
            game.tell("An amazingly offensive noise issues from the violin.")
    elif game.bit(prso, "VILLAIN"):
        return jigs_up(
            game,
            f"You are so engrossed in the role of the {_name(game, prso)}"
            "that\nyou kill yourself, just as he would have done!",
        )
    else:
        return False
    return True


@verb("SEND")
def sender(game: Game, cmd: Command) -> bool:
    """SENDER"""
    prso = _object(cmd)
    if game.object_action(cmd):
        return True
    if game.bit(prso, "VILLAIN"):
        game.tell(f"Why would you send for the {_name(game, prso)}?")
    else:
        game.tell("That doesn't make sends.")
    return True


@verb("BLAST")
def blast(game: Game, cmd: Command) -> bool:
    """BLAST: only in the safe does it do anything (and that is silence here)."""
    if game.state.location != "SAFE":
        game.tell("I don't really know how to do that.")
    return True


@verb("BLOIN")
def breathe(game: Game, cmd: Command) -> bool:
    """BREATHE: blowing into something is inflating it with your lungs."""
    return game.perform_verb("INFLA", cmd.prso, "LUNGS")
