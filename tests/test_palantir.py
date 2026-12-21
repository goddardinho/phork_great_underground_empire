from __future__ import annotations

from phork.engine import Game
from phork.model import PLAYER
from tests.helpers import make_game


def at(room: str, *carried: str) -> Game:
    game = make_game()
    game.state.location = room
    game.state.thief_active = False
    game.set_flag("ALWAYS-LIT", True)
    for object_id in carried:
        game.remove(object_id)
    game.state.contents[PLAYER] = list(carried)
    return game


def test_the_door_describes_its_lock_and_what_is_in_it() -> None:
    game = at("PRM", "SCREW")
    out = game.execute("look")
    assert "A keyhole\ncovered by a thin metal lid lies within the lock." in out
    game.execute("open lid")
    game.execute("put screwdriver in keyhole")
    out = game.execute("look")
    assert "A keyhole\nlies within the lock.\nA screwdriver is in place within the keyhole." in out


def test_the_lid_must_be_open_and_only_small_tools_fit() -> None:
    game = at("PRM", "SCREW", "BLABE")
    assert game.execute("put screwdriver in keyhole") == "The lid is in the way."
    game.execute("open lid")
    assert game.execute("put blue label in keyhole") == "The blue label doesn't fit."
    game.execute("put screwdriver in keyhole")
    assert game.execute("put screwdriver in keyhole") == "The screwdriver is already in the keyhole"
    assert game.holder_of("SCREW") == "O:PKH1"
    game.insert("STICK", PLAYER)
    assert game.execute("put stick in keyhole") == "The keyhole is blocked."
    assert game.execute("close lid") == "The keyhole is occupied."


def test_the_key_is_pushed_out_onto_the_mat() -> None:
    game = at("PRM", "MAT", "SCREW")
    game.execute("open lid")
    assert game.execute("put mat under door") == "The mat fits easily under the door."
    out = game.execute("put screwdriver in keyhole")
    assert out.startswith("There is a faint noise from behind the door and a small cloud of\n")
    assert out.endswith("Done.")
    assert game.holder_of("PKEY") is None and game.state.matobj == "PKEY"
    assert "Lying on the mat is a rusty iron key." in game.execute("look")
    assert game.execute("look under door") == "The welcome mat is under the door."
    out = game.execute("take mat")
    assert out.startswith("As the mat is moved, a rusty iron key falls from it")
    assert game.holder_of("PKEY") == "R:PRM"


def test_the_key_is_lost_without_the_mat() -> None:
    game = at("PRM", "SCREW")
    game.execute("open lid")
    game.execute("put screwdriver in keyhole")
    assert game.holder_of("PKEY") is None and game.state.matobj is None


def test_the_lid_falls_when_you_take_the_second_thing_from_the_keyhole() -> None:
    game = at("PRM", "SCREW", "STICK")
    game.execute("open lid")
    game.execute("put screwdriver in keyhole")
    game.execute("take screwdriver")
    assert game.bit("PLID1", "OPENBIT")
    assert "The lid falls to cover the keyhole." in game.execute("take screwdriver")
    assert not game.bit("PLID1", "OPENBIT")


def test_the_door_opens_only_with_the_rusty_key() -> None:
    game = at("PRM", "PKEY", "KEYS", "LAMP")
    assert game.execute("open door") == "The door is locked."
    assert game.execute("unlock door with keys") == "These are apparently the wrong keys."
    assert game.execute("unlock door with lamp") == "It can't be unlocked with that."
    assert game.execute("unlock door with rusty key") == "The door is now unlocked."
    assert game.execute("lock door with lamp") == "It can't be locked with that."
    assert game.execute("open door") == "The door is now open."
    assert game.execute("close door") == "The door is now closed."
    assert game.execute("lock door with rusty key") == "The door is locked."
    assert game.execute("open door") == "The door is locked."


def test_the_key_cannot_unlock_a_blocked_keyhole() -> None:
    game = at("PRM", "PKEY", "SCREW")
    game.execute("open lid")
    game.execute("put screwdriver in keyhole")
    assert game.execute("unlock door with rusty key") == "The keyhole is blocked."


def test_turning_the_key_locks_or_unlocks_the_door() -> None:
    game = at("PRM", "PKEY")
    assert game.execute("turn rusty key with rusty key").endswith("The door is now unlocked.")
    assert game.flag("PUNLOCK")
    assert game.execute("turn rusty key with rusty key").endswith("The door is locked.")
    assert not game.flag("PUNLOCK")


def test_going_through_the_door_takes_the_mat_along() -> None:
    game = at("PRM", "MAT", "PKEY")
    game.execute("put mat under door")
    game.execute("unlock door with rusty key")
    game.execute("open door")
    game.execute("north")
    assert game.state.location == "PALAN" and game.flag("PALAN-SOLVE")
    game.execute("examine table")  # the mat is only brought over by a command with an object
    assert game.holder_of("MAT") == "R:PALAN"


def test_small_papers_go_under_the_door() -> None:
    game = at("PRM", "BLABE", "LAMP")
    out = game.execute("put blue label under door")
    assert out == "The paper is very small and vanishes under the door."
    assert game.holder_of("BLABE") == "R:PALAN"
    assert game.execute("put lamp under door") == "There's not enough room under this door."


def test_looking_through_the_window() -> None:
    game = at("PRM")
    out = game.execute("look through window")
    assert out.startswith("Dreary Room\nThis is a small and rather dreary room")
    assert "massive wooden door" not in out
    assert "In the center of the table sits a blue crystal sphere." in out
    assert game.state.location == "PRM"
    game.state.location = "PALAN"
    assert game.execute("look through window").startswith("Tiny Room\n")
    game.set_bit("PDOOR", "OPENBIT")
    assert game.execute("look through window") == "The door is open, dummy."
    assert game.execute("go through window") == "Perhaps if you were diced...."


def test_looking_through_the_keyhole() -> None:
    game = at("PRM")
    assert game.execute("look through keyhole") == "No light can be seen through the keyhole."
    game.set_bit("PLID1", "OPENBIT")
    game.remove("PKEY")
    assert "lighted room" in game.execute("look through keyhole")


def test_the_spheres_show_each_others_rooms() -> None:
    game = at("PALAN")
    out = game.execute("look in blue sphere")
    assert "a distant room, which can be described clearly...." in out
    assert "Sooty Room" in out and "red crystal sphere" not in out
    assert out.endswith("The vision fades, revealing only an ordinary crystal sphere.")
    assert game.state.location == "PALAN"
    assert game.bit("PALAN", "OVISON")
    game.state.location = "SPAL"
    assert "Dingy Closet" in game.execute("look in red sphere")
    game.state.location = "CAGER"
    assert "Dreary Room" in game.execute("look in white sphere")


def test_a_sphere_in_your_hands_shows_your_own_room() -> None:
    game = at("LROOM", "PALAN", "PAL3")
    out = game.execute("look in blue sphere")
    assert "Living Room" in out
    assert "An astonished adventurer is staring into a crystal sphere." in out
    assert game.state.location == "LROOM"


def test_a_sphere_that_sees_its_own_room_says_so() -> None:
    game = at("PALAN")
    game.remove("PAL3")
    game.insert("PAL3", "R:PALAN")
    out = game.execute("look in blue sphere")
    assert "An astonished adventurer is staring into a crystal sphere." in out


def test_a_sphere_shows_only_darkness_when_the_room_is_dark() -> None:
    game = at("PALAN")
    game.set_flag("ALWAYS-LIT", False)
    game.remove("STOVE")
    game.clear_room_bit("SPAL", "RLIGHTBIT")
    assert game.execute("look in blue sphere") == "You see only darkness."


def test_a_sphere_in_the_thiefs_bag_shows_only_darkness() -> None:
    game = at("PALAN")
    game.remove("PAL3")
    game.state.thief_bag.append("PAL3")
    assert game.execute("look in blue sphere") == "You see only darkness."
