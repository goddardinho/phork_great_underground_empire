from __future__ import annotations

from phork.engine import Game
from phork.model import PLAYER, State
from tests.helpers import FixedRandom, make_game

SLAVERING = "Oh, no!  You walked into the slavering fangs of a lurking grue."


def dying(carrying: list[str], deaths: int = 0, location: str = "CELLA") -> Game:
    """A player in a dark room (no lamp lit) who will walk into a grue on the next move."""
    game = make_game()
    game.rng = FixedRandom(99)
    game.state.location = location
    game.state.deaths = deaths
    game.state.score = game.state.raw_score = 30
    for object_id in carrying:
        game.remove(object_id)
    game.state.contents[PLAYER] = list(carrying)
    return game


def test_first_death_text_and_afterlife() -> None:
    game = dying([])
    out = game.execute("north")
    assert out == (
        SLAVERING + "\n\n"
        "As you take your last breath, you feel relieved of your burdens. The\n"
        "feeling passes as you find yourself before the gates of Hell, where\n"
        "the spirits jeer at you and deny you entry.  Your senses are\n"
        "disturbed.  The objects in the dungeon appear indistinct, bleached of\n"
        "color, even unreal."
    )
    state = game.state
    assert (state.location, state.deaths, state.score) == ("LLD1", 1, 20)
    assert state.player_action == "DEAD-FUNCTION" and game.lit()
    assert game.gwim_disabled  # the dead are not given things they did not name


def test_belongings_are_scattered_and_treasures_taken_away() -> None:
    game = dying(["SWORD", "ADVER", "LAMP", "CHALI"])
    game.execute("north")
    # The lamp goes first, then the rest in order, one per room of the source's RANDOM-LIST.
    assert game.holder_of("LAMP") == "R:LROOM"
    assert game.holder_of("SWORD") == "R:KITCH"
    assert game.holder_of("ADVER") == "R:CLEAR"
    # A treasure goes to the first room in the ROOMS list that is not end game, air or water.
    assert game.holder_of("CHALI") == "R:" + next(
        r
        for r in game.world.room_order
        if not game.world.rooms[r].flags & {"RENDGAME", "RAIRBIT", "RWATERBIT"}
    )
    assert game.contents_of(PLAYER) == []


def test_a_lamp_lying_in_another_room_is_fetched_to_the_front() -> None:
    game = dying(["SWORD"])
    assert game.holder_of("LAMP") == "R:LROOM"
    game.execute("north")
    assert game.holder_of("LAMP") == "R:LROOM" and game.holder_of("SWORD") == "R:KITCH"


def test_death_closes_the_trap_door_latch_and_stops_deadly_clocks() -> None:
    game = dying([])
    game.set_bit("DOOR", "TOUCHBIT")
    game.state.clocks["FUSIN"].tick = 2
    game.execute("north")
    assert not game.bit("DOOR", "TOUCHBIT")
    assert game.state.clocks["FUSIN"].tick == 0 and game.state.clocks["LNTIN"].tick == 350


def test_the_dead_are_limited() -> None:
    game = dying([])
    game.execute("north")
    assert game.execute("inventory") == "You have no possessions."
    assert game.execute("score") == "How can you think of your score in your condition?"
    assert game.execute("open ghost") == "Even such a simple action is beyond your capabilities."
    assert game.execute("take ghost") == "Your hand passes through its object."
    assert game.execute("pray") == "Your prayers are not heard."
    assert game.execute("look").splitlines()[:2] == [
        "The room looks strange and unearthly and objects appear indistinct.",
        "Entrance to Hades",
    ]


def test_a_ghost_may_walk() -> None:
    game = dying([])
    game.execute("north")
    assert (
        game.execute("east") == "Some invisible force prevents you from passing through the gate."
    )


def test_praying_at_the_altar_brings_you_back() -> None:
    game = dying([])
    game.execute("north")
    game.state.location = "TEMP2"
    out = game.execute("pray")
    assert out.startswith("From the distance the sound of a lone trumpet is heard.")
    state = game.state
    assert (state.location, state.player_action, game.flag("ALWAYS-LIT")) == ("FORE1", None, False)
    assert state.deaths == 1 and game.bit("LAMP", "OVISON") and not game.gwim_disabled


def test_the_third_death_ends_the_game_with_a_score() -> None:
    game = dying([], deaths=2)
    game.state.score = game.state.raw_score = 130
    out = game.execute("north")
    assert out == (
        SLAVERING + "\n"
        "You clearly are a suicidal maniac.  We don't allow psychotics in the\n"
        "cave, since they may harm other adventurers.  Your remains will be\n"
        "installed in the Land of the Living Dead, where your fellow\n"
        "adventurers  may gloat over them.\n"
        "\n"
        "Your score is 120 [total of 616 points], in 1 move.\n"
        "This score gives you the rank of Novice Adventurer."
    )
    assert game.finished and game.state.deaths == 2


def test_score_verb_says_would_be() -> None:
    game = make_game()
    game.execute("look")
    assert game.execute("score") == (
        "\nYour score would be 0 [total of 616 points], in 2 moves.\n"
        "This score gives you the rank of Beginner."
    )


def test_deaths_survive_a_save_round_trip() -> None:
    game = dying(["LAMP"])
    game.execute("north")
    restored = State.from_dict(game.state.to_dict())
    assert restored == game.state
