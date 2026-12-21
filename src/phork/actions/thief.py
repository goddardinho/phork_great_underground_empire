"""The thief (act1.mud, util.mud): his demon, which wanders the rooms robbing them and, in the
dark, the player; his routine, which answers the fight demon and what is given or thrown to
him; the chalice he guards and his treasure room. Importing this module registers them."""

from __future__ import annotations

from phork.actions.villains import snarf_object
from phork.engine.describe import print_contents, room_info
from phork.engine.game import Game
from phork.engine.melee import winning
from phork.engine.parser import Command
from phork.engine.registry import daemon, object_action, room_action, verb
from phork.model import PLAYER, object_holder, room_holder

THIEF = "THIEF"
STILL = "STILL"  # the stiletto
TREASURE_ROOM = "TREAS"


def _string(game: Game, name: str) -> str:
    value = game.world.strings[name]
    assert isinstance(value, str)
    return value


def _name(game: Game, object_id: str) -> str:
    return game.name(object_id)


def thief_room(game: Game) -> str | None:
    """OROOM of the thief: the room he stands in where he can be seen, if any."""
    holder = game.holder_of(THIEF)
    return holder[2:] if holder is not None and holder.startswith("R:") else None


def lift_from_room(game: Game, room: str, chance: int) -> list[str]:
    """ROB-ROOM: valuables lying in the room, each taken with the given chance. Returned the way
    the source builds its list: the last one taken comes first."""
    taken: list[str] = []
    for item in list(game.contents_of(room_holder(room))):
        if (
            game.otval(item) > 0
            and not game.bit(item, "SACREDBIT")
            and game.bit(item, "OVISON")
            and game.prob(chance)
        ):
            game.remove(item)
            game.set_bit(item, "TOUCHBIT")
            taken.insert(0, item)
    return taken


def lift_from_player(game: Game) -> list[str]:
    """ROB-ADV: the valuables the player is carrying (the last one taken first)."""
    taken: list[str] = []
    for item in list(game.contents_of(PLAYER)):
        if game.otval(item) > 0 and not game.bit(item, "SACREDBIT"):
            game.remove(item)
            taken.insert(0, item)
    return taken


def rob_room(game: Game, room: str, chance: int) -> None:
    """ROB-ROOM into the thief's bag."""
    game.state.thief_bag[0:0] = lift_from_room(game, room, chance)


def rob_adv(game: Game) -> None:
    """ROB-ADV into the thief's bag."""
    game.state.thief_bag[0:0] = lift_from_player(game)


def drop_bag(game: Game, room: str) -> None:
    for item in game.state.thief_bag:
        game.insert(item, room_holder(room))
    game.state.thief_bag = []


def advance(game: Game) -> None:
    """The thief moves to the next room of the source's list where he can work."""
    state = game.state
    rooms = game.world.room_order
    while True:
        room = rooms[state.thief_index]
        state.thief_index = (state.thief_index + 1) % len(rooms)
        if (
            game.room_bit(room, "RSACREDBIT")
            or game.room_bit(room, "RENDGAME")
            or not game.room_bit(room, "RLANDBIT")
        ):
            continue
        state.thief_room = room
        state.thief_flag = False
        return


def forget_rope(game: Game) -> None:
    if "ROPE" in game.state.thief_bag:
        game.set_flag("DOME-FLAG", False)


def _meet_player(game: Game, room: str, here: str | None, dead: bool) -> tuple[bool, str | None]:
    """The thief and the player are in the same room, which has no light of its own. Returns
    whether the demon is finished for this turn, and where the thief is now."""
    state = game.state
    if not dead and room == TREASURE_ROOM:
        return False, here  # he does not move from his treasures
    if not state.thief_flag:
        bag = list(state.thief_bag)
        if (
            not dead
            and here is None
            and game.prob(30)
            and game.holder_of(STILL) == object_holder(THIEF)
        ):
            game.insert(THIEF, room_holder(room))
            game.tell(
                "Someone carrying a large bag is casually leaning against one of the\n"
                "walls here.  He does not speak, but it is clear from his aspect that\n"
                "the bag will be taken only over his dead body."
            )
            state.thief_flag = True
            return True, here
        fighting = here is not None and game.bit(THIEF, "FIGHTBIT")
        if fighting and not winning(game, THIEF):
            game.tell(
                "Your opponent, determining discretion to be the better part of\n"
                "valor, decides to terminate this little contretemps.  With a rueful\n"
                "nod of his head, he steps backward into the gloom and disappears."
            )
            game.remove(THIEF)
            game.clear_bit(THIEF, "FIGHTBIT")
            snarf_object(game, THIEF, STILL)
            return True, here
        if fighting and game.prob(90):
            return False, here
        if here is not None and game.prob(30):
            game.tell(
                "The holder of the large bag just left, looking disgusted. \n"
                "Fortunately, he took nothing."
            )
            game.remove(THIEF)
            snarf_object(game, THIEF, STILL)
            return True, here
        if game.prob(70):
            return True, here
        if not dead:
            if STILL in state.thief_bag:
                state.thief_bag.remove(STILL)
                game.insert(STILL, object_holder(THIEF))
            rob_room(game, room, 100)
            rob_adv(game)
            state.thief_flag = True
            if bag != state.thief_bag and here is None:
                game.tell(
                    "A seedy-looking individual with a large bag just wandered through\n"
                    "the room.  On the way through, he quietly abstracted all valuables\n"
                    'from the room and from your possession, mumbling something about\n"Doing '
                    'unto others before.."'
                )
            elif here is not None:
                snarf_object(game, THIEF, STILL)
                if bag != state.thief_bag:
                    game.tell(
                        "The other occupant just left, still carrying his large bag.  You may\n"
                        "not have noticed that he robbed you blind first."
                    )
                else:
                    game.tell(
                        "The other occupant (he of the large bag), finding nothing of value,\n"
                        "left disgusted."
                    )
                game.remove(THIEF)
                here = None
            else:
                game.tell(
                    "A 'lean and hungry' gentleman just wandered through, carrying a\n"
                    "large bag.  Finding nothing of value, he left disgruntled."
                )
    elif here is not None:
        if not game.prob(30):
            return True, here
        bag = list(state.thief_bag)
        rob_room(game, room, 100)
        rob_adv(game)
        forget_rope(game)
        if bag == state.thief_bag:
            game.tell(
                "The other occupant (he of the large bag), finding nothing of value,\n"
                "left disgusted."
            )
        else:
            game.tell(
                "The other occupant just left, still carrying his large bag.  You may\n"
                "not have noticed that he robbed you blind first."
            )
        game.remove(THIEF)
        here = None
        snarf_object(game, THIEF, STILL)
    return False, here


def _hack_room(game: Game, room: str, here_room: str) -> None:
    """The thief goes through a room the player has seen, taking what he fancies."""
    state = game.state
    rob_room(game, room, 75)
    maze = _string(game, "MAZEDESC")
    if game.world.rooms[room].name == maze and game.world.rooms[here_room].name == maze:
        # the player is in the maze too: he is heard rather than seen
        for item in list(game.contents_of(room_holder(room))):
            if game.bit(item, "TAKEBIT") and game.bit(item, "OVISON") and game.prob(40):
                # a flag of 3 is a line break before and after, and <TELL "" 1> adds another
                game.tell(
                    '\nYou hear, off in the distance, someone saying "My, I wonder what\nthis fine '
                    f'{_name(game, item)} is doing here."'
                )
                game.tell("")
                if game.prob(60, 80):
                    game.remove(item)
                    game.set_bit(item, "TOUCHBIT")
                    state.thief_bag.insert(0, item)
                break
        return
    for item in list(game.contents_of(room_holder(room))):
        if (
            game.otval(item) == 0
            and game.bit(item, "TAKEBIT")
            and game.bit(item, "OVISON")
            and game.prob(20, 40)
        ):
            game.remove(item)
            game.set_bit(item, "TOUCHBIT")
            state.thief_bag.insert(0, item)
            if room == here_room:
                game.tell(f"You suddenly notice that the {_name(game, item)} vanished.")
            break
    forget_rope(game)


@daemon
def robber(game: Game) -> bool:
    """ROBBER: each turn the thief works the room he is in, then moves on to the next and works
    that one too. In the room of the player he robs them, but only where there is no light of
    its own (an unlit room)."""
    state = game.state
    if not state.thief_active:
        return False
    dead = game.flag("DEAD")
    player_room = state.location
    room = state.thief_room
    seen = room in state.seen_rooms
    once = False
    while True:
        here = thief_room(game)
        if here is not None:
            room = here
        if room == TREASURE_ROOM and room != player_room:
            if here is not None:
                if game.holder_of(STILL) == room_holder(TREASURE_ROOM):
                    snarf_object(game, THIEF, STILL)
                game.remove(THIEF)
                for item in game.contents_of(room_holder(room)):
                    game.set_bit(item, "OVISON")
                here = None
            for item in list(state.thief_bag):
                if game.otval(item) > 0:
                    state.thief_bag.remove(item)
                    game.insert(item, room_holder(room))
                    if item == "EGG":
                        game.set_flag("EGG-SOLVE", True)
                        game.set_bit(item, "OPENBIT")
        elif room == player_room and not game.room_bit(room, "RLIGHTBIT"):
            lit = game.lit(room)
            finished, here = _meet_player(game, room, here, dead)
            if finished:
                return True
            if not game.lit(room) and lit and state.location == room:
                game.tell("The thief seems to have left you in the dark.")
        elif here is not None and THIEF in game.contents_of(room_holder(room)):
            snarf_object(game, THIEF, STILL)
            game.remove(THIEF)
            here = None
        else:
            if game.holder_of(STILL) == room_holder(room):
                snarf_object(game, THIEF, STILL)
            if seen:
                _hack_room(game, room, player_room)
        once = not once
        if not once:
            break
        advance(game)
        room = state.thief_room
        seen = room in state.seen_rooms
    if room != TREASURE_ROOM:
        for item in list(state.thief_bag):
            if game.otval(item) == 0 and game.prob(30, 70):
                state.thief_bag.remove(item)
                game.insert(item, room_holder(room))
                if room == player_room:
                    game.tell(
                        "The robber, rummaging through his bag, dropped a few items he found\n"
                        "valueless."
                    )
    return True


def bomb(game: Game, object_id: str) -> bool:
    """BOMB?: the brick with a lit fuse."""
    return (
        object_id == "BRICK"
        and game.holder_of("FUSE") == object_holder("BRICK")
        and game.state.clocks["FUSIN"].tick != 0
    )


@object_action("ROBBER-FUNCTION")
def robber_function(game: Game, cmd: Command) -> bool:
    state = game.state
    here = game.state.location
    verb = cmd.verb
    if verb == "FGHT?":
        if game.holder_of(STILL) == object_holder(THIEF):
            return False
        if game.holder_of(STILL) == room_holder(here):
            snarf_object(game, THIEF, STILL)
            game.tell(
                "The robber, somewhat surprised at this turn of events, nimbly\n"
                "retrieves his stilletto."
            )
            return True
        return False
    if verb == "DEAD!":
        if state.thief_bag:
            game.tell("  His booty remains.")
            drop_bag(game, here)
        if here == TREASURE_ROOM:
            announced = False
            for item in list(game.contents_of(room_holder(here))):
                if item in ("CHALI", THIEF):
                    continue
                game.set_bit(item, "OVISON")
                # a flag of 2 is a line break before the text and none after it
                if not announced:
                    announced = True
                    game.tell(
                        "\nAs the thief dies, the power of his magic decreases, and his\n"
                        "treasures reappear:",
                        end="",
                    )
                game.tell(f"\n  A {_name(game, item)}", end="")
                inside = game.contents_of(object_holder(item))
                if inside and game.see_inside(item):
                    game.tell(", with ")
                    game.tell(print_contents(game, inside), end="")
        state.thief_active = False
        return True
    if verb == "1ST?":
        return game.prob(20, 75)
    if verb == "OUT!":
        state.thief_active = False
        game.clear_bit(STILL, "OVISON")
        state.odesc1[THIEF] = _string(game, "ROBBER-U-DESC")
        return True
    if verb == "HELLO" and game.prop(THIEF, "ODESC1") == _string(game, "ROBBER-U-DESC"):
        game.tell(
            "The thief, being temporarily incapacitated, is unable to acknowledge\n"
            "your greeting with his usual graciousness."
        )
        return True
    if verb == "IN!":
        if state.thief_room == here:
            game.tell(
                "The robber revives, briefly feigning continued unconsciousness, and\n"
                "when he sees his moment, scrambles away from you."
            )
        state.thief_active = True
        state.odesc1[THIEF] = _string(game, "ROBBER-C-DESC")
        game.set_bit(STILL, "OVISON")
        return True
    if cmd.prso == "KNIFE" and verb == "THROW" and not game.bit(THIEF, "FIGHTBIT"):
        if game.prob(10, 0):
            ending = "."
            if state.thief_bag:
                drop_bag(game, here)
                ending = ", but the contents of his bag fall on the floor."
            game.tell(
                "You evidently frightened the robber, though you didn't hit him.  He\n"
                f"flees{ending}"
            )
            game.remove(THIEF)
        else:
            game.tell(
                "You missed.  The thief makes no attempt to take the knife, though it\n"
                "would be a fine addition to the collection in his bag.  He does seem\n"
                "angered by your attempt."
            )
            game.set_bit(THIEF, "FIGHTBIT")
        return True
    if verb in ("THROW", "GIVE") and cmd.prso is not None and cmd.prso != THIEF:
        if state.ostrength[THIEF] < 0:
            state.ostrength[THIEF] = -state.ostrength[THIEF]
            state.thief_active = True
            game.set_bit(STILL, "OVISON")
            state.odesc1[THIEF] = _string(game, "ROBBER-C-DESC")
            game.tell("Your proposed victim suddenly recovers consciousness.")
        if bomb(game, cmd.prso):
            game.tell(
                "The thief seems rather offended by your offer.  Do you think he's as\n"
                "stupid as you are?"
            )
        else:
            game.remove(cmd.prso)
            state.thief_bag.insert(0, cmd.prso)
            name = _name(game, cmd.prso)
            if game.otval(cmd.prso) > 0:
                game.set_flag("THIEF-ENGROSSED", True)
                game.tell(
                    "The thief is taken aback by your unexpected generosity, but accepts\n"
                    f"the {name} and stops to admire its beauty."
                )
            else:
                game.tell(f"The thief places the {name} in his bag and thanks\nyou politely.")
        return True
    if verb == "TAKE":
        game.tell("Once you got him, what would you do with him?")
        return True
    return False


@object_action("CHALICE")
def chalice(game: Game, cmd: Command) -> bool:
    """CHALICE: taking it while the thief defends his treasure room is a mistake."""
    if cmd.verb != "TAKE" or cmd.prso is None:
        return False
    if (
        game.holder_of(cmd.prso) == room_holder(TREASURE_ROOM)
        and game.holder_of(THIEF) == room_holder(TREASURE_ROOM)
        and game.bit(THIEF, "FIGHTBIT")
        and game.state.thief_active
        and game.prop(THIEF, "ODESC1") != _string(game, "ROBBER-U-DESC")
    ):
        game.tell(
            "Realizing just in time that you'd be stabbed in the back if you\n"
            "attempted to take the chalice, you return to the fray."
        )
        return True
    return False


def thief_in_treasure(game: Game) -> None:
    here = room_holder(game.state.location)
    items = list(game.contents_of(here))
    if len(items) > 2:
        game.tell(
            "The thief gestures mysteriously, and the treasures in the room\nsuddenly vanish."
        )
    for item in items:
        if item not in ("CHALI", THIEF):
            game.clear_bit(item, "OVISON")


@room_action("TREASURE-ROOM")
def treasure_room(game: Game, verb: str) -> bool:
    """TREASURE-ROOM: entering the thief's hideaway brings him to its defence."""
    state = game.state
    here = state.location
    if state.thief_active and verb == "GO-IN":
        if thief_room(game) != here:
            game.tell(
                "You hear a scream of anguish as you violate the robber's hideaway. \n"
                "Using passages unknown to you, he rushes to its defense."
            )
            if thief_room(game) is not None:
                game.remove(THIEF)
            game.set_bit(THIEF, "FIGHTBIT")
            state.thief_room = here
            rooms = game.world.room_order
            state.thief_index = (rooms.index(here) + 1) % len(rooms)
            game.insert(THIEF, room_holder(here))
        else:
            game.set_bit(THIEF, "FIGHTBIT")
        thief_in_treasure(game)
    return False


@verb("TREAS", "TEMPL")
def treasure_and_temple(game: Game, cmd: Command) -> bool:
    """TREAS: the words that carry you between the temple and the treasure room."""
    here = game.state.location
    if cmd.verb == "TREAS" and here == "TEMP1":
        game.goto(TREASURE_ROOM)
        room_info(game)
    elif cmd.verb == "TEMPL" and here == TREASURE_ROOM:
        game.goto("TEMP1")
        room_info(game)
    else:
        game.tell("Nothing happens.")
    return True
