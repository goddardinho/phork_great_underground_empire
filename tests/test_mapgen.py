from __future__ import annotations

import math
import xml.etree.ElementTree as ET

from phork.mapgen.__main__ import DEFAULT_OUT
from phork.mapgen.render import COMPASS, load_layout, panel_links, render_all
from phork.model import load_world
from tests.helpers import WORLD_PATH

WORLD = load_world(WORLD_PATH)
LAYOUT = load_layout()


def _pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a < b else (b, a)


def test_every_room_is_on_exactly_one_panel_and_in_its_own_cell() -> None:
    seen: set[str] = set()
    for panel in LAYOUT.panels:
        cells = list(panel.rooms.values())
        assert len(cells) == len(set(cells)), f"two rooms share a cell on {panel.id}"
        for room in panel.rooms:
            assert room in WORLD.rooms, room
            assert room not in seen, f"{room} is on two panels"
            seen.add(room)


def test_every_exit_between_rooms_of_a_panel_is_drawn() -> None:
    for panel in LAYOUT.panels:
        drawn = {_pair(link.a, link.b) for link in panel_links(WORLD, panel)}
        wanted = {
            _pair(room_id, exit_.to)
            for room_id in panel.rooms
            for exit_ in WORLD.rooms[room_id].exits.values()
            if exit_.kind != "blocked" and exit_.to in panel.rooms and exit_.to != room_id
        }
        wrapped = {_pair(*key.split(">")) for key in panel.wraps}
        assert drawn | wrapped == wanted, panel.id
        assert wrapped <= wanted, panel.id


def test_every_hint_in_the_layout_is_for_a_line_that_is_drawn() -> None:
    for panel in LAYOUT.panels:
        drawn = {_pair(link.a, link.b) for link in panel_links(WORLD, panel)}
        for hints in (panel.via, panel.labels, dict.fromkeys(panel.straight)):
            for key in hints:
                a, b = key.split(">")
                assert _pair(a, b) in drawn, f"{panel.id}: {key} is not a line on the map"


def test_a_name_in_the_layout_is_for_a_room_on_that_panel() -> None:
    for panel in LAYOUT.panels:
        assert set(panel.names) <= set(panel.rooms), panel.id


def test_an_arrow_off_the_map_points_the_way_its_exit_does() -> None:
    for panel in LAYOUT.panels:
        for key, (ux, uy, _) in panel.stub_dirs.items():
            room, target = key.split(">")
            for direction, exit_ in WORLD.rooms[room].exits.items():
                if exit_.to == target and direction in COMPASS:
                    cx, cy = COMPASS[direction]
                    angle = math.degrees(math.atan2(uy, ux) - math.atan2(cy, cx))
                    assert abs((angle + 180) % 360 - 180) <= 45, f"{panel.id}: {key} ({direction})"


def test_the_svg_is_well_formed_and_names_its_rooms() -> None:
    for name, svg in render_all(WORLD, LAYOUT).items():
        ET.fromstring(svg)
        panel = next(p for p in LAYOUT.panels if f"{p.id}.svg" == name)
        for room in panel.rooms:
            assert panel.names.get(room, WORLD.rooms[room].name).split()[0] in svg


def test_the_committed_maps_are_the_ones_the_data_makes() -> None:
    for name, svg in render_all(WORLD, LAYOUT).items():
        committed = (DEFAULT_OUT / name).read_text(encoding="utf-8")
        assert committed == svg, f"{name} is out of date: run python -m phork.mapgen"
