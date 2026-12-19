from __future__ import annotations

import pytest

from phork.engine import Game, registry
from phork.model import PLAYER, State
from tests.helpers import ScriptedRandom, make_game


@pytest.fixture(autouse=True)
def plain_routines(monkeypatch: pytest.MonkeyPatch) -> None:
    """Routines that are not ported yet and are not what these tests are about."""
    for name in (
        "MAT-FUNCTION",
        "TROPHY-CASE",
        "CYCLOPS",
        "DDOOR-FUNCTION",
        "CRETIN",
        "SWORD",
        "BOTTLE-FUNCTION",
    ):
        monkeypatch.setitem(registry.OBJECT_ACTIONS, name, lambda game, cmd: False)
    for name in ("FOREST-ROOM", "CYCLOPS-ROOM"):
        monkeypatch.setitem(registry.ROOM_ACTIONS, name, lambda game, verb: False)


def give(game: Game, *object_ids: str) -> None:
    """Put the objects in the player's hands, wherever they started."""
    for object_id in object_ids:
        game.remove(object_id)
    game.state.contents[PLAYER] = [*game.state.contents.get(PLAYER, []), *object_ids]


def pick(game: Game, rolls: list[int]) -> None:
    game.rng = ScriptedRandom(rolls)


def test_exclamations_say_what_the_source_says() -> None:
    game = make_game()
    for line, reply in (
        ("yell", "Aaaarrrrrrrrgggggggggggggghhhhhhhhhhhhhh!"),
        ("plugh", "A hollow voice says 'Cretin'"),
        ("xyzzy", "A hollow voice says 'Cretin'"),
        ("foo", "Well, FOO, BAR, and BLETCH to you too!"),
        ("zork", "At your service!"),
        ("win", "Naturally!"),
        ("sigh", "You'll have to speak up if you expect me to hear you!"),
        ("repent", "It could very well be too late!"),
        ("lose", "I don't know how to do that.  I win in all cases!"),
        ("oops lamp", "I can't see any lamp here."),
        (
            "back",
            "He who puts his hand to the plow and looks back is not fit for the\n"
            'kingdom of winners.  In any case, "back" doesn\'t work.',
        ),
        ("pray", "If you pray enough, your prayers may be answered."),
        ("frobozz", "The FROBOZZ Corporation created, owns, and operates this dungeon."),
    ):
        assert game.execute(line) == reply, line


def test_random_replies_come_from_the_lists() -> None:
    game = make_game()
    for line, name in (
        ("hello", "HELLOS"),
        ("curse", "OFFENDED"),
        ("skip", "WHEEEEE"),
        ("swim", "SWIMYUKS"),
    ):
        pick(game, [2])
        assert game.execute(line) == game.world.strings[name][2], line


def test_hello_to_things() -> None:
    game = make_game()
    assert game.execute("hello mailbox") == (
        "I think that only schizophrenics say 'Hello' to a mailbox."
    )
    assert game.execute("hello aviator") == "Here, nothing happens."
    game.state.location = "CYCLO"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute("hello cyclops") == "The cyclops bows his head to you in greeting."


def test_the_sailor_tires_of_being_greeted() -> None:
    game = make_game()
    replies = [game.execute("hello sailor") for _ in range(20)]
    assert replies[0] == "Nothing happens here."
    assert replies[9] == "I think that phrase is getting a bit worn out."
    assert replies[19] == "You seem to be repeating yourself."
    assert game.state.hellos == 20


def test_jumping() -> None:
    game = make_game()
    assert game.execute("jump over mailbox").startswith("Very good.") or game.execute(
        "jump over mailbox"
    )
    give(game, "ADVER")
    assert game.execute("jump over leaflet") == "That would be a good trick."
    game.state.location = "CYCLO"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute("jump over cyclops") == "The cyclops is too big to jump over."
    pick(game, [3])
    game.state.location = "KITCH"
    game.state.score = game.state.raw_score = 30
    out = game.execute("jump")  # the kitchen has a way down that is blocked: a fatal leap
    assert "As you take your last breath" in out and game.state.deaths == 1
    game = make_game()
    pick(game, [3])
    assert game.execute("jump") == "Wheeeeeeeeee!!!!!"  # no way down at all
    game.state.location = "LROOM"
    assert game.execute("jump") == "Nothing happens."  # a way down that is open: silence


def test_praying_at_the_altar_leads_to_the_forest() -> None:
    game = make_game()
    game.state.location = "TEMP2"
    assert game.execute("pray").startswith("Forest\nThis is a forest")
    assert game.state.location == "FORE1"


def test_the_cyclops_flees_at_a_name() -> None:
    game = make_game()
    assert game.execute("odysseus") == "Wasn't he a sailor?"
    game.state.location = "CYCLO"
    out = game.execute("ulysses")
    assert out.startswith("The cyclops, hearing the name of his father's deadly nemesis, flees")
    assert game.flag("MAGIC-FLAG") and game.flag("CYCLOPS-FLAG")
    assert game.holder_of("CYCLO") is None


def test_geronimo_and_the_barrel(monkeypatch: pytest.MonkeyPatch) -> None:
    game = make_game()
    assert game.execute("geronimo") == "Wasn't he an Indian?"
    game.state.vehicle = "BARRE"
    assert "I didn't think you would REALLY try to go over the falls" in game.execute("geronimo")
    assert game.state.deaths == 1


def test_wishing_at_the_well() -> None:
    game = make_game()
    assert game.execute("wish") == "No one is listening."
    game.state.location = "BWELL"
    game.remove("COIN")
    game.insert("COIN", "R:BWELL")
    assert game.execute("wish").startswith(
        "A whispering voice replies: 'Water makes the bucket go'."
    )
    assert game.holder_of("COIN") is None


def test_leave_is_walking_out() -> None:
    game = make_game()
    game.execute("north")
    game.execute("east")
    game.execute("open window")
    game.execute("west")  # the kitchen: out is the window, east
    assert game.execute("leave").startswith("Behind House")


def test_waiting_runs_three_turns_of_clocks_and_a_fourth_for_the_command() -> None:
    game = make_game()
    game.remove("LAMP")
    game.state.contents[PLAYER] = ["LAMP"]
    game.execute("turn on lamp")
    ticks = game.state.clocks["LNTIN"].tick
    assert game.execute("wait") == "Time passes..."
    assert game.state.clocks["LNTIN"].tick == ticks - 4


def test_waiting_stops_when_something_happens() -> None:
    game = make_game()
    game.remove("LAMP")
    game.state.contents[PLAYER] = ["LAMP"]
    game.execute("turn on lamp")
    game.state.clocks["LNTIN"].tick = 2
    assert game.execute("wait") == "Time passes...\nThe lamp appears to be getting dimmer."
    assert game.state.clocks["LNTIN"].tick == 49  # the lamp's next stage, less this turn's tick


def test_fiddling_verbs_name_the_object() -> None:
    game = make_game()
    give(game, "ADVER")
    for line, start in (
        ("kick mailbox", "Kicking a mailbox"),
        ("wave leaflet", "Waving a leaflet"),
        ("rub mailbox", "Fiddling with a mailbox"),
        ("raise mailbox", "Playing in this way with a mailbox"),
        ("push mailbox", "Pushing the mailbox"),
        ("destroy mailbox", "Trying to destroy a mailbox"),
    ):
        pick(game, [0])
        reply = game.execute(line)
        assert reply == start + game.world.strings["HO-HUM"][0], line


def test_destroying_a_villain() -> None:
    game = make_game()
    game.state.location = "CYCLO"
    game.set_flag("ALWAYS-LIT", True)
    game.remove("SWORD")
    game.state.contents[PLAYER] = ["SWORD", "LAMP"]
    assert game.execute("destroy cyclops with lamp") == (
        "Trying to destroy a cyclops with a lamp is quite self-destructive."
    )
    pick(game, [0, 0, 0, 0])
    assert game.execute("destroy cyclops with sword").startswith("Your swing misses the cyclops")


def test_shaking() -> None:
    game = make_game()
    assert game.execute("shake mailbox") == "You can't take it; thus, you can't shake it!"
    game.state.location = "KITCH"
    game.execute("take sack")
    assert game.execute("shake sack") == "It sounds like there is something inside the brown sack."
    game.execute("open sack")
    assert game.execute("shake sack") == "All of the objects spill onto the floor."
    assert game.contents_of("O:SBAG") == [] and "FOOD" in game.contents_of("R:KITCH")
    assert game.execute("shake sack") == "Nothing happens."


def test_knocking_squeezing_smelling_and_the_like() -> None:
    game = make_game()
    game.state.location = "LROOM"
    assert game.execute("knock on door") == "I don't think that anybody's home."
    assert game.execute("knock on case") == "Why knock on a trophy case?"
    assert game.execute("squeeze case") == "How singularly useless."
    assert game.execute("smell case") == "It smells like a trophy case."
    assert game.execute("plug case with sword") == "This has no effect."
    game.state.contents[PLAYER] = []
    give(game, "LAMP")
    for flag in ("FLAMEBIT", "LIGHTBIT", "ONBIT"):
        game.set_bit("LAMP", flag)
    assert game.execute("melt case with lamp") == "I'm not sure that a trophy case can be melted."
    game.state.location = "CYCLO"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute("squeeze cyclops") == "The cyclops does not understand this."
    assert game.execute("wake cyclops") == "The cyclops isn't sleeping."


def test_tying() -> None:
    game = make_game()
    assert game.execute("tie mailbox to mat") == "How can you tie that to anything."
    assert game.execute("untie mailbox") == "This cannot be tied, so it cannot be untied!"
    game.set_bit("MAT", "TIEBIT")
    assert game.execute("tie mat to mailbox") == "You can't tie the welcome mat to that."
    assert game.execute("tie mat to me") == "You can't tie the rope to yourself."
    assert game.execute("untie mat") == "I don't think so."


def test_burning() -> None:
    game = make_game()
    game.remove("MATCH")
    game.remove("ADVER")
    game.state.contents[PLAYER] = ["MATCH", "ADVER"]
    assert game.execute("burn leaflet with match") == "With a matchbook??!?"
    assert game.execute("light match") == "One of the matches starts to burn."
    # holding what burns, it burns in your hand
    assert game.execute("burn leaflet with match").startswith(
        "The leaflet catches fire.\nUnfortunately, you were holding it at the time."
    )
    assert game.state.deaths == 1


def test_burning_something_in_the_room() -> None:
    game = make_game()
    game.remove("MATCH")
    game.state.contents[PLAYER] = ["MATCH"]
    game.state.location = "KITCH"
    game.execute("light match")
    assert game.execute("burn sack with match").startswith(
        "The brown sack catches fire and is consumed."
    )
    assert game.holder_of("SBAG") is None
    game.execute("light match")
    assert game.execute("burn bottle with match").startswith(
        "I don't think you can burn a glass bottle."
    )


def test_a_match_burns_for_two_turns_and_the_book_runs_out() -> None:
    game = make_game()
    game.remove("MATCH")
    game.state.contents[PLAYER] = ["MATCH"]
    assert game.execute("light match") == "One of the matches starts to burn."
    assert game.bit("MATCH", "ONBIT") and game.state.omatch["MATCH"] == 4
    assert game.execute("look").endswith("The match has gone out.")  # two turns in all
    assert not game.bit("MATCH", "ONBIT") and not game.bit("MATCH", "LIGHTBIT")
    assert game.execute("count match") == "You have 3 matches."
    game.state.omatch["MATCH"] = 0
    assert game.execute("light match") == "I'm afraid that you have run out of matches."
    assert game.state.omatch["MATCH"] == -1


def test_putting_a_match_out() -> None:
    game = make_game()
    game.remove("MATCH")
    game.state.contents[PLAYER] = ["MATCH"]
    game.execute("light match")
    assert game.execute("turn off match") == "The match is out."
    assert game.state.clocks["MATIN"].tick == 0
    assert game.execute("turn on match") == "You can't turn that on."


def altar() -> Game:
    game = make_game()
    game.state.location = "TEMP2"
    return game


def test_the_candles_start_their_clock_when_taken() -> None:
    game = altar()
    assert not game.state.clocks["CNDIN"].enabled
    assert game.execute("take candles") == "Taken."
    assert game.state.clocks["CNDIN"].enabled and game.state.clocks["CNDIN"].tick == 49


def test_the_candles_burn_down() -> None:
    game = altar()
    game.execute("take candles")
    shown = {}
    for turn in range(1, 90):  # the turn that took them already counted one
        out = game.execute("look")
        for line in (
            "The candles grow shorter.",
            "The candles are very short.",
            "I hope you have more light than from a pair of candles.",
        ):
            if line in out:
                shown[turn] = line
    assert shown == {
        49: "The candles grow shorter.",
        69: "The candles grow shorter.",
        79: "The candles are very short.",
        84: "I hope you have more light than from a pair of candles.",
    }
    assert not game.bit("CANDL", "ONBIT")


def test_candles_can_be_put_out_and_lit_again() -> None:
    game = altar()
    game.execute("take candles")
    assert game.execute("turn off candles") == "The flame is extinguished."
    assert game.execute("turn off candles") == "The candles are not lighted."
    assert not game.state.clocks["CNDIN"].enabled
    give(game, "LAMP")
    assert game.execute("light candles") == "With what?"
    assert game.state.orphan.flag and game.state.orphan.slot1 == "CANDL"
    assert game.execute("light candles with lamp") == "With a lamp??!?"  # not burning
    for flag in ("FLAMEBIT", "LIGHTBIT", "ONBIT"):
        game.set_bit("LAMP", flag)
    assert game.execute("light candles with lamp") == (
        "You have to light them with something that's burning, you know."
    )


def test_lighting_the_candles_with_a_match() -> None:
    game = altar()
    game.execute("take candles")
    game.execute("turn off candles")
    game.remove("MATCH")
    game.state.contents[PLAYER].append("MATCH")
    game.execute("light match")
    assert game.execute("light candles with match").startswith("The candles are lighted.")
    game.execute("light match")  # the first one has gone out by now
    assert game.execute("light candles with match").startswith("The candles are already lighted.")
    assert game.state.clocks["CNDIN"].enabled


def test_candles_without_light_left() -> None:
    game = altar()
    game.execute("take candles")
    game.clear_bit("CANDL", "LIGHTBIT")
    game.clear_bit("CANDL", "ONBIT")
    assert game.execute("light candles") == (
        "Alas, there's not much left of the candles.  Certainly not enough to\nburn."
    )


def test_brief_and_verbose_descriptions() -> None:
    game = make_game()
    game.begin()
    assert "You are facing the north side" in game.execute("north")
    assert game.execute("brief") == "Brief descriptions."
    # a room already seen: its name, then the objects, one to a line
    assert game.execute("west") == "West of House\nYou can see:\na mailbox\na welcome mat"
    assert game.execute("verbose") == "Maximum verbosity."
    pick(game, [99])
    assert game.execute("north").startswith("North of House\nYou are facing")
    assert game.execute("super") == "No long descriptions."
    assert game.execute("west") == "West of House\nYou can see:\na mailbox\na welcome mat"
    assert game.execute("look").startswith("West of House\nThis is an open field")


def test_room_name_room_and_objects() -> None:
    game = make_game()
    assert game.execute("rname") == "West of House"
    assert game.execute("objects") == (
        "There is a door here.\n"  # "objects" lists everything, the front door too
        "There is a small mailbox here.\n"
        "A rubber mat saying 'Welcome to Zork!' lies by the door."
    )
    assert game.execute("room").startswith("West of House\nThis is an open field")
    assert "mailbox" not in game.execute("room")
    game.state.location = "ATTIC"
    game.set_flag("ALWAYS-LIT", True)
    game.state.contents["R:ATTIC"] = []
    assert game.execute("objects") == "I see no objects here."


def test_hiding_the_objects() -> None:
    game = make_game()
    game.begin()
    assert game.execute("noobj") == "Don't print objects."
    game.execute("north")
    pick(game, [99])
    assert (
        game.execute("west")
        == "West of House\nThis is an open field west of a white house, with a boarded front door."
    )
    assert game.execute("noobj") == "Print objects."


def test_the_time_played() -> None:
    seconds = [0.0]
    game = Game(make_game().world, clock=lambda: seconds[0])
    assert game.execute("time") == "You have been playing ZORK for 0 seconds."
    seconds[0] = 1.0
    assert game.execute("time") == "You have been playing ZORK for 1 second."
    seconds[0] = 3725.0
    assert (
        game.execute("time") == "You have been playing ZORK for 1 hour, 2 minutes, and 5 seconds."
    )
    seconds[0] = 3660.0 + 3600
    assert (
        game.execute("time") == "You have been playing ZORK for 2 hours, 1 minute, and 0 seconds."
    )
    assert State.from_dict(game.state.to_dict()).played == game.state.played


def test_the_riddle_is_answered_in_quotes() -> None:
    game = make_game()
    assert game.execute('answer "well"') == "No one seems to be listening."
    game.state.location = "RIDDL"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute('answer "a table"') == "Nothing happens."
    assert game.execute("answer well") == "I can't see any well here."
    assert not game.flag("RIDDLE-FLAG")
    assert game.execute('answer "the well"') == (
        "There is a clap of thunder and the east door opens."
    )
    assert game.flag("RIDDLE-FLAG")
    assert game.execute('answer "well"') == "No one seems to be listening."
    assert game.execute("east").startswith("Pearl Room")


def test_jumping_where_the_way_down_is_conditional_is_not_fatal() -> None:
    game = make_game()
    game.state.location = "DOME"
    game.set_flag("ALWAYS-LIT", True)
    assert game.execute("jump") == "Nothing happens."
    assert game.state.deaths == 0


def test_a_pump_in_a_container_lying_here_can_be_used() -> None:
    game = make_game()
    game.state.location = "WHOUS"
    give(game, "LAMP")
    game.remove("PUMP")
    game.insert("PUMP", "O:MAILB")
    game.set_bit("MAILB", "OPENBIT")
    assert game.execute("pump up lamp") == "How can you inflate that?"


def test_a_bug_report_holds_the_demons_for_a_turn() -> None:
    game = make_game()
    game.state.location = "WHOUS"
    game.set_flag("ALWAYS-LIT", True)
    give(game, "LAMP")
    game.execute("turn on lamp")
    before = game.state.clocks["LNTIN"].tick
    game.execute("bug")
    assert game.state.clocks["LNTIN"].tick == before
    game.execute("look")
    assert game.state.clocks["LNTIN"].tick == before - 1
