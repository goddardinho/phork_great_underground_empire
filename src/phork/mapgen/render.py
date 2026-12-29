"""Draws the maps: one SVG per region panel, from the game's own rooms and exits.

`world.json` supplies the rooms, their names, light and exits; `map_layout.json` says which panel
each room is on and where it sits (the game's geography is not a flat grid, so the layout is
placed by hand). Every line drawn is an exit of the game, so the map cannot drift from it.

The drawing follows the look of the boxed maps: rooms are small rectangles on a grid, passages
run straight and turn at right angles or at 45 degrees, and a legend explains the line styles.
The SVG is written by hand: no third-party packages.
"""

from __future__ import annotations

import json
import math
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from phork.mapgen.routing import Side, Wire, route_wires
from phork.model import Exit, World

LAYOUT_PATH = Path(__file__).parent.parent / "data" / "map_layout.json"

Point = tuple[float, float]

CELL_W = 150.0
CELL_H = 90.0
BOX_W = 116.0
BOX_H = 42.0
STUB_LEN = 28.0
PIN_GAP = 22.0
CHAMFER = 14.0
LOOP_R = 7.0
PAD = 60.0
LEGEND_W = 700.0
INK = "#2b2118"
PAPER = "#ddd6c4"
BRICK = "#c6bda6"
BOX_FILL = "#f4efe0"
FONT = "Georgia, 'Times New Roman', serif"

# the way each exit points on the page (x to the right, y down)
COMPASS: dict[str, Point] = {
    "NORTH": (0.0, -1.0),
    "SOUTH": (0.0, 1.0),
    "EAST": (1.0, 0.0),
    "WEST": (-1.0, 0.0),
    "NE": (0.7071, -0.7071),
    "NW": (-0.7071, -0.7071),
    "SE": (0.7071, 0.7071),
    "SW": (-0.7071, 0.7071),
}
# where a short arrow for an exit that is not a compass point leaves the box
STUB_ONLY: dict[str, Point] = {
    "UP": (0.45, -0.9),
    "DOWN": (0.45, 0.9),
    "ENTER": (-0.9, 0.45),
    "EXIT": (-0.9, -0.45),
    "LAUNC": (0.9, 0.45),
    "LAND": (0.9, -0.45),
}
SHORT = {
    "NORTH": "N",
    "SOUTH": "S",
    "EAST": "E",
    "WEST": "W",
    "NE": "NE",
    "NW": "NW",
    "SE": "SE",
    "SW": "SW",
    "UP": "U",
    "DOWN": "D",
    "ENTER": "in",
    "EXIT": "out",
    "LAUNC": "launch",
    "LAND": "land",
    "#!#!#": "window",
}
OPPOSITE = {
    "NORTH": "SOUTH",
    "SOUTH": "NORTH",
    "EAST": "WEST",
    "WEST": "EAST",
    "NE": "SW",
    "SW": "NE",
    "NW": "SE",
    "SE": "NW",
    "UP": "DOWN",
    "DOWN": "UP",
    "ENTER": "EXIT",
    "EXIT": "ENTER",
    "LAUNC": "LAND",
    "LAND": "LAUNC",
}


@dataclass
class Panel:
    id: str
    title: str
    subtitle: str
    rooms: dict[str, Point]
    decor: list[dict[str, Any]]
    labels: dict[str, str]  # a word on a line, for "A>B"
    stub_labels: dict[str, str]  # what to call the place an exit off the panel goes to
    stub_dirs: dict[str, tuple[float, float, float]]  # direction, and how long the arrow is
    via: dict[str, list[Point]]  # points a line passes through, for "A>B"
    wraps: dict[str, str]  # "A>B": a way that wraps round to B, drawn as a looped arrow at A
    straight: list[str]  # "A>B": a line drawn straight, with arrows and labels, not by sides
    names: dict[str, str]  # a name to write for a room whose own name it shares with others
    cell: tuple[float, float]  # the width and height of a cell of the grid, in points
    router: str  # "grid": lines are routed at right angles round the rooms, as in the maze


@dataclass
class Layout:
    panels: list[Panel]

    def panel_of(self, room: str) -> Panel | None:
        for panel in self.panels:
            if room in panel.rooms:
                return panel
        return None


def load_layout(path: Path = LAYOUT_PATH) -> Layout:
    data = json.loads(path.read_text(encoding="utf-8"))
    panels = [
        Panel(
            id=p["id"],
            title=p["title"],
            subtitle=p.get("subtitle", ""),
            rooms={k: (float(v[0]), float(v[1])) for k, v in p["rooms"].items()},
            decor=p.get("decor", []),
            labels=p.get("labels", {}),
            stub_labels=p.get("stub_labels", {}),
            stub_dirs={
                k: (float(v[0]), float(v[1]), float(v[2]) if len(v) > 2 else STUB_LEN)
                for k, v in p.get("stub_dirs", {}).items()
            },
            via={k: [(float(x), float(y)) for x, y in v] for k, v in p.get("via", {}).items()},
            wraps=p.get("wraps", {}),
            straight=p.get("straight", []),
            names=p.get("names", {}),
            cell=(float(p["cell"][0]), float(p["cell"][1])) if "cell" in p else (CELL_W, CELL_H),
            router=p.get("router", ""),
        )
        for p in data["panels"]
    ]
    return Layout(panels)


def _n(value: float) -> str:
    return f"{value:.1f}"


@dataclass
class Canvas:
    """SVG elements in the panel's own coordinates, and the box that holds them."""

    parts: list[str] = field(default_factory=list)
    x0: float = math.inf
    y0: float = math.inf
    x1: float = -math.inf
    y1: float = -math.inf

    def extend(self, x0: float, y0: float, x1: float, y1: float) -> None:
        self.x0, self.y0 = min(self.x0, x0), min(self.y0, y0)
        self.x1, self.y1 = max(self.x1, x1), max(self.y1, y1)

    def add(self, element: str) -> None:
        self.parts.append(element)


def _text(
    x: float,
    y: float,
    text: str,
    size: float,
    anchor: str = "middle",
    style: str = "normal",
    weight: str = "normal",
    fill: str = INK,
) -> str:
    return (
        f'<text x="{_n(x)}" y="{_n(y)}" font-family="{FONT}" font-size="{_n(size)}" '
        f'font-style="{style}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">'
        f"{escape(text)}</text>"
    )


def _wrap(name: str) -> list[str]:
    lines = textwrap.wrap(name, 15, break_on_hyphens=False) or [name]
    if len(lines) > 2:
        lines = [lines[0], " ".join(lines[1:])]
    return lines


# ---- which exits become lines ---------------------------------------------------------------


@dataclass
class Link:
    """The exits between two rooms of a panel, drawn as one line."""

    a: str
    b: str
    forward: list[tuple[str, Exit]] = field(default_factory=list)  # exits a -> b
    backward: list[tuple[str, Exit]] = field(default_factory=list)  # exits b -> a


def panel_links(world: World, panel: Panel) -> list[Link]:
    """One link for each pair of rooms of the panel that have an exit between them."""
    links: dict[tuple[str, str], Link] = {}
    for room_id in panel.rooms:
        for direction, exit_ in world.rooms[room_id].exits.items():
            target = exit_.to
            if exit_.kind == "blocked" or target is None or target == room_id:
                continue
            if target not in panel.rooms:
                continue
            key = (room_id, target) if room_id < target else (target, room_id)
            if f"{room_id}>{target}" in panel.wraps:
                continue
            link = links.setdefault(key, Link(key[0], key[1]))
            (link.forward if room_id == key[0] else link.backward).append((direction, exit_))
    return list(links.values())


def _agree(link: Link) -> bool:
    """Do the ways there and back lead back the way you came (north, then south)?"""
    forward = {d for d, _ in link.forward}
    backward = {d for d, _ in link.backward}
    return all(OPPOSITE.get(d) in backward for d in forward) and all(
        OPPOSITE.get(d) in forward for d in backward
    )


def _special(exits: list[tuple[str, Exit]]) -> bool:
    """A way that needs something: a door, a key, an action."""
    return bool(exits) and all(e.kind != "room" for _, e in exits)


# ---- routing: straight runs, turning at right angles or 45 degrees ---------------------------


def _first_leg(exits: list[tuple[str, Exit]], p: Point, q: Point) -> str:
    """How a line leaves its first room: 'h' along the page, 'v' down it, or 'd' diagonally."""
    for direction, _ in exits:
        if direction in ("EAST", "WEST"):
            return "h"
        if direction in ("NORTH", "SOUTH"):
            return "v"
        if direction in ("NE", "NW", "SE", "SW"):
            return "d"
    return "h" if abs(q[0] - p[0]) >= abs(q[1] - p[1]) else "v"


def _elbow(p: Point, q: Point, first: str) -> list[Point]:
    """The points of a line from p to q: straight if it can be, otherwise with one turn."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    if abs(dx) < 0.5 or abs(dy) < 0.5 or abs(abs(dx) - abs(dy)) < 0.5:
        return [p, q]
    if first == "h":
        return [p, (q[0], p[1]), q]
    if first == "v":
        return [p, (p[0], q[1]), q]
    step = min(abs(dx), abs(dy))
    return [p, (p[0] + math.copysign(step, dx), p[1] + math.copysign(step, dy)), q]


def _route(points: list[Point], first: str) -> list[Point]:
    out: list[Point] = [points[0]]
    for index in range(1, len(points)):
        p, q = out[-1], points[index]
        leg = first if index == 1 else ("h" if abs(q[0] - p[0]) >= abs(q[1] - p[1]) else "v")
        out.extend(_elbow(p, q, leg)[1:])
    return out


def _leave(center: Point, toward: Point) -> Point:
    """Where a line from a room's centre towards `toward` leaves the room's box."""
    dx, dy = toward[0] - center[0], toward[1] - center[1]
    tx = (BOX_W / 2) / abs(dx) if dx else math.inf
    ty = (BOX_H / 2) / abs(dy) if dy else math.inf
    t = min(tx, ty)
    return center[0] + dx * t, center[1] + dy * t


def _chamfer(points: list[Point]) -> str:
    """The path through the points, with each corner cut off at 45 degrees."""
    d = f"M{_n(points[0][0])},{_n(points[0][1])}"
    for index in range(1, len(points) - 1):
        a, b, c = points[index - 1], points[index], points[index + 1]
        la, lc = math.hypot(b[0] - a[0], b[1] - a[1]), math.hypot(c[0] - b[0], c[1] - b[1])
        cut = min(CHAMFER, la / 2.2, lc / 2.2)
        p = (b[0] + (a[0] - b[0]) / la * cut, b[1] + (a[1] - b[1]) / la * cut)
        q = (b[0] + (c[0] - b[0]) / lc * cut, b[1] + (c[1] - b[1]) / lc * cut)
        d += f" L{_n(p[0])},{_n(p[1])} L{_n(q[0])},{_n(q[1])}"
    return d + f" L{_n(points[-1][0])},{_n(points[-1][1])}"


def _unit(p: Point, q: Point) -> Point:
    length = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0
    return (q[0] - p[0]) / length, (q[1] - p[1]) / length


def _leaves_by_exit(exits: list[tuple[str, Exit]], leaving: Point) -> bool:
    """Does the line leave the room the way some exit points? (Ends with no compass exit, such as
    up and down, always do.)"""
    vectors = [COMPASS[d] for d, _ in exits if d in COMPASS]
    return not vectors or any(v[0] * leaving[0] + v[1] * leaving[1] > 0.8 for v in vectors)


def _end_labels(exits: list[tuple[str, Exit]], leaving: Point, every: bool = False) -> list[str]:
    """What to write where a line leaves a room: up and down, and any direction that the line
    does not itself show (every direction, for a line drawn straight)."""
    shown: list[str] = []
    for direction, _ in exits:
        vector = COMPASS.get(direction)
        if (
            not every
            and vector is not None
            and vector[0] * leaving[0] + vector[1] * leaving[1] > 0.8
        ):
            continue
        label = SHORT.get(direction, direction.lower())
        if label not in shown:
            shown.append(label)
    return shown


def _pin(
    center: Point, exits: list[tuple[str, Exit]], leaving: Point
) -> tuple[Point, Point, Point] | None:
    """When no exit at this end leaves by the side the straight line would, the line leaves by
    the exit's own side instead: the point on that side, the point just outside it, and the
    way out. None if the straight line already agrees with the exits."""
    vectors = [COMPASS[d] for d, _ in exits if d in COMPASS]
    if any(v[0] * leaving[0] + v[1] * leaving[1] > 0.8 for v in vectors):
        return None
    for vx, vy in vectors:
        if vx == 0 or vy == 0:
            edge = (center[0] + vx * BOX_W / 2, center[1] + vy * BOX_H / 2)
            return edge, (edge[0] + vx * PIN_GAP, edge[1] + vy * PIN_GAP), (vx, vy)
    return None


def _draw_link(
    canvas: Canvas,
    link: Link,
    a: Point,
    b: Point,
    via: list[Point],
    label: str | None,
    by_sides: bool = True,
    fixed: list[Point] | None = None,
) -> None:
    if fixed is not None:  # a route worked out for the whole panel
        route = list(fixed)
    else:
        first = _first_leg(link.forward or link.backward, a, b)
        if not by_sides:  # straight from room to room, through any points it is given
            route = [a, *via, b]
        elif not link.forward:  # only the way back is an exit: it decides how the line leaves b
            first = _first_leg(link.backward, b, a)
            route = list(reversed(_route([b, *reversed(via), a], first)))
        else:
            route = _route([a, *via, b], first)
        pin_a = _pin(a, link.forward, _unit(route[0], route[1])) if by_sides else None
        pin_b = _pin(b, link.backward, _unit(route[-1], route[-2])) if by_sides else None
        if pin_a or pin_b:
            if pin_a:
                first = "v" if pin_a[2][0] == 0 else "h"
            inner = _route([pin_a[1] if pin_a else a, *via, pin_b[1] if pin_b else b], first)
            route = ([pin_a[0]] if pin_a else []) + inner + ([pin_b[0]] if pin_b else [])
        if not pin_a:
            route[0] = _leave(a, route[1])
        if not pin_b:
            route[-1] = _leave(b, route[-2])
    both = bool(link.forward and link.backward)
    differ = both and not _agree(link)
    dotted = _special(link.forward) or _special(link.backward)
    style = ' stroke-dasharray="1.5 6" stroke-width="3.4"' if dotted else ' stroke-width="1.8"'
    # when the line leaves each room by the side of its exit, the picture already says the ways
    # there and back differ, so they need no arrows
    honest = all(
        _leaves_by_exit(exits, _unit(here, nxt))
        for exits, here, nxt in (
            (link.forward, route[0], route[1]),
            (link.backward, route[-1], route[-2]),
        )
    )
    arrow_end = bool(link.forward) and (not link.backward or (differ and not honest))
    arrow_start = bool(link.backward) and (not link.forward or (differ and not honest))
    markers = (' marker-start="url(#arrow)"' if arrow_start else "") + (
        ' marker-end="url(#arrow)"' if arrow_end else ""
    )
    canvas.add(
        f'<path d="{_chamfer(route)}" fill="none" stroke="{INK}" stroke-linecap="round" '
        f'stroke-linejoin="round"{style}{markers}/>'
    )
    for x, y in route:
        canvas.extend(x, y, x, y)
    for exits, here, nxt in (
        (link.forward, route[0], route[1]),
        (link.backward, route[-1], route[-2]),
    ):
        ux, uy = _unit(here, nxt)
        words = _end_labels(exits, (ux, uy), not by_sides)
        if not words:
            continue
        text = (" or " if not by_sides else ", ").join(words)
        side = 1 if ux + uy >= 0 else -1
        reach = math.hypot(nxt[0] - here[0], nxt[1] - here[1])
        # a line drawn straight has its words further out, clear of other lines at the box
        along = 13 if by_sides else min(52.0, max(13.0, reach / 2 - 20))
        if not by_sides and len(text) > 3:
            along = 8.0  # long words start at the room, where they cannot meet the other end's
        x = here[0] + ux * along - uy * 9 * side
        y = here[1] + uy * along + ux * 9 * side
        anchor = "middle"
        if not by_sides:
            anchor = "end" if x < here[0] else "start"
        elif len(text) > 1:  # more than a letter is set beside the line, not across it
            if abs(ux) >= abs(uy):
                anchor, x = ("start" if ux > 0 else "end"), here[0] + ux * 6
            else:
                anchor = "end" if x < here[0] else "start"
                x = here[0] - uy * 6 * side
        canvas.add(_text(x, y + 4, text, 10.5, anchor=anchor, style="italic"))
    if label:
        mid = (
            route[len(route) // 2]
            if len(route) % 2
            else (
                (route[len(route) // 2 - 1][0] + route[len(route) // 2][0]) / 2,
                (route[len(route) // 2 - 1][1] + route[len(route) // 2][1]) / 2,
            )
        )
        width = 6.2 * len(label) + 8
        canvas.add(
            f'<rect x="{_n(mid[0] - width / 2)}" y="{_n(mid[1] - 9)}" width="{_n(width)}" '
            f'height="16" fill="{PAPER}"/>'
        )
        canvas.add(_text(mid[0], mid[1] + 3.5, label, 11, style="italic"))


def loop_path(sx: float, sy: float, ux: float, uy: float, r: float = LOOP_R) -> str:
    """A short stem from (sx, sy) in the direction (ux, uy) ending in a small closed loop: a way
    that goes round and comes back."""
    tx, ty = sx + ux * 6, sy + uy * 6
    fx, fy = tx + ux * 2 * r, ty + uy * 2 * r  # the far side of the loop
    return (
        f"M{_n(sx)},{_n(sy)} L{_n(tx)},{_n(ty)} "
        f"A{_n(r)},{_n(r)} 0 1 1 {_n(fx)},{_n(fy)} A{_n(r)},{_n(r)} 0 1 1 {_n(tx)},{_n(ty)}"
    )


def _loop_arrow(canvas: Canvas, center: Point, direction: str, caption: str | None = None) -> None:
    ux, uy = COMPASS.get(direction) or STUB_ONLY.get(direction, (1.0, 0.0))
    length = math.hypot(ux, uy)
    ux, uy = ux / length, uy / length
    sx, sy = _leave(center, (center[0] + ux * 1000, center[1] + uy * 1000))
    if ux == 0 or uy == 0:
        # off to one side, so it does not sit on a line that leaves by the same side
        sx, sy = sx - 34 * abs(uy), sy - 14 * abs(ux)
    canvas.add(
        f'<path d="{loop_path(sx, sy, ux, uy)}" fill="none" stroke="{INK}" stroke-width="1.8" '
        'stroke-linecap="round"/>'
    )
    reach = 6 + 2 * LOOP_R
    canvas.extend(sx - 12, sy - 12, sx + ux * reach + 12, sy + uy * reach + 12)
    if caption:
        # to the left of the loop, clear of any line that leaves the same side
        cx, cy = sx + ux * (6 + LOOP_R), sy + uy * (6 + LOOP_R)
        canvas.add(_text(cx - LOOP_R - 8, cy + 4, caption, 10.5, anchor="end", style="italic"))
        canvas.extend(cx - LOOP_R - 8 - 6.0 * len(caption), cy - 8, cx, cy + 8)


def _draw_loops(canvas: Canvas, world: World, panel: Panel, room_id: str, center: Point) -> None:
    """Ways that come back to the room they left, or that wrap round to another room of the
    panel, as a looped arrow on the side they leave by."""
    seen: set[str] = set()
    for direction, exit_ in world.rooms[room_id].exits.items():
        if exit_.kind == "blocked" or direction in seen:
            continue
        caption = panel.wraps.get(f"{room_id}>{exit_.to}")
        if exit_.to == room_id or caption is not None:
            seen.add(direction)
            _loop_arrow(canvas, center, direction, caption)


def _draw_stubs(
    canvas: Canvas, world: World, layout: Layout, panel: Panel, room_id: str, center: Point
) -> None:
    """Exits that leave the panel: a short arrow and where it goes."""
    used: set[str] = set()
    for direction, exit_ in world.rooms[room_id].exits.items():
        target = exit_.to
        if exit_.kind == "blocked" or target is None or target in panel.rooms or target in used:
            continue
        used.add(target)
        override = panel.stub_dirs.get(f"{room_id}>{target}")
        vector = (
            override[:2]
            if override
            else COMPASS.get(direction) or STUB_ONLY.get(direction, (1.0, 0.0))
        )
        length = math.hypot(*vector)
        ux, uy = vector[0] / length, vector[1] / length
        reach = override[2] if override else STUB_LEN
        sx, sy = _leave(center, (center[0] + ux * 1000, center[1] + uy * 1000))
        ex, ey = sx + ux * reach, sy + uy * reach
        dash = (
            ' stroke-dasharray="1.5 6" stroke-width="3.4"'
            if exit_.kind != "room"
            else ' stroke-width="1.8"'
        )
        canvas.add(
            f'<line x1="{_n(sx)}" y1="{_n(sy)}" x2="{_n(ex)}" y2="{_n(ey)}" stroke="{INK}" '
            f'stroke-linecap="round"{dash} marker-end="url(#arrow)"/>'
        )
        lines = [panel.stub_labels.get(f"{room_id}>{target}") or world.rooms[target].name]
        elsewhere = layout.panel_of(target)
        if elsewhere is not None:
            lines.append(f"({elsewhere.title})")
        anchor = "start" if ux > 0.3 else "end" if ux < -0.3 else "middle"
        lx = ex + (6 if anchor == "start" else -6 if anchor == "end" else 0)
        if abs(ux) > 0.8:
            ly = ey - 13 * (len(lines) - 1) / 2 + 1
        elif uy >= 0:
            ly = ey + 14
        else:
            ly = ey - 8 - 13 * (len(lines) - 1)
        for i, line in enumerate(lines):
            canvas.add(
                _text(
                    lx,
                    ly + 13 * i,
                    line,
                    11 if i == 0 else 10,
                    anchor=anchor,
                    style="italic" if i else "normal",
                )
            )
        width = max(len(line) for line in lines) * 5.8
        lo = lx - (width if anchor == "end" else width / 2 if anchor == "middle" else 0)
        canvas.extend(lo, ly - 12, lo + width, ly + 13 * len(lines))
        canvas.extend(ex - 2, ey - 2, ex + 2, ey + 2)


def _side_of(exits: list[tuple[str, Exit]], me: Point, other: Point) -> Side:
    """The side of a room a line leaves by: the side its exit points to, or for a diagonal or
    up and down, whichever of the two (or four) sides faces the room it goes to."""
    toward = (other[0] - me[0], other[1] - me[1])
    sides: list[Side] = []
    for direction, _ in exits:
        vector = COMPASS.get(direction)
        if vector is None:
            continue
        if vector[0] == 0 or vector[1] == 0:
            return (int(vector[0]), int(vector[1]))
        sides = [(1 if vector[0] > 0 else -1, 0), (0, 1 if vector[1] > 0 else -1)]
        break
    sides = sides or [(1, 0), (-1, 0), (0, 1), (0, -1)]
    return max(sides, key=lambda side: side[0] * toward[0] + side[1] * toward[1])


def render_panel(world: World, layout: Layout, panel: Panel) -> str:
    canvas = Canvas()
    cw, ch = panel.cell
    centers = {room: (x * cw, y * ch) for room, (x, y) in panel.rooms.items()}
    for cx, cy in centers.values():
        canvas.extend(cx - BOX_W / 2, cy - BOX_H / 2, cx + BOX_W / 2, cy + BOX_H / 2)

    # the outline of a place the rooms stand in, such as the house
    for item in panel.decor:
        x0, y0 = item["x0"] * cw, item["y0"] * ch
        x1, y1 = item["x1"] * cw, item["y1"] * ch
        canvas.extend(x0, y0, x1, y1)
        canvas.add(
            f'<rect x="{_n(x0)}" y="{_n(y0)}" width="{_n(x1 - x0)}" height="{_n(y1 - y0)}" '
            f'fill="none" stroke="{INK}" stroke-width="1.1" stroke-dasharray="5 4"/>'
        )
        if item.get("label"):
            canvas.add(_text(x0 + 8, y0 + 15, item["label"], 12.5, anchor="start", style="italic"))

    links = panel_links(world, panel)
    routes: dict[tuple[str, str], list[Point]] = {}
    if panel.router == "grid":
        wires = [
            Wire(
                (link.a, link.b),
                link.a,
                link.b,
                _side_of(link.forward, centers[link.a], centers[link.b]),
                _side_of(link.backward, centers[link.b], centers[link.a]),
            )
            for link in links
            if f"{link.a}>{link.b}" not in panel.straight
            and f"{link.b}>{link.a}" not in panel.straight
        ]
        routes = route_wires(centers, wires, (BOX_W, BOX_H), PIN_GAP, (cw, ch))
    for link in links:
        key, back = f"{link.a}>{link.b}", f"{link.b}>{link.a}"
        via = [(x * cw, y * ch) for x, y in panel.via.get(key, [])] or [
            (x * cw, y * ch) for x, y in reversed(panel.via.get(back, []))
        ]
        label = panel.labels.get(key) or panel.labels.get(back)
        straight = key in panel.straight or back in panel.straight
        by_sides = not straight
        fixed = routes.get((link.a, link.b))
        _draw_link(canvas, link, centers[link.a], centers[link.b], via, label, by_sides, fixed)

    for room_id, center in centers.items():
        _draw_loops(canvas, world, panel, room_id, center)
        _draw_stubs(canvas, world, layout, panel, room_id, center)

    for room_id, (cx, cy) in centers.items():
        room = world.rooms[room_id]
        shape = (
            f'x="{_n(cx - BOX_W / 2)}" y="{_n(cy - BOX_H / 2)}" width="{_n(BOX_W)}" '
            f'height="{_n(BOX_H)}" rx="2"'
        )
        canvas.add(f'<rect {shape} fill="{BOX_FILL}" stroke="{INK}" stroke-width="1.8"/>')
        if "RLIGHTBIT" not in room.flags:
            canvas.add(f'<rect {shape} fill="url(#dark)" stroke="none"/>')
        lines = _wrap(panel.names.get(room_id, room.name))
        size = min(12.0, 12.0 * 15 / max(len(line) for line in lines))  # a long word is set smaller
        for i, line in enumerate(lines):
            y = cy + 4 + (i - (len(lines) - 1) / 2) * 13.5
            canvas.add(_text(cx, y, line, size, weight="bold"))

    return _page(canvas, panel)


# ---- the page: background, title, legend ------------------------------------------------------


def _defs() -> str:
    return (
        "<defs>"
        '<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="11" '
        'markerHeight="11" markerUnits="userSpaceOnUse" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker>'
        '<pattern id="dark" width="5" height="5" patternUnits="userSpaceOnUse" '
        'patternTransform="rotate(45)">'
        f'<rect width="5" height="5" fill="{INK}" opacity="0.22"/>'
        f'<line x1="0" y1="0" x2="0" y2="5" stroke="{INK}" stroke-width="1.6" opacity="0.5"/>'
        "</pattern>"
        # a wall of stones for the background
        '<pattern id="stones" width="120" height="64" patternUnits="userSpaceOnUse">'
        f'<g fill="none" stroke="{BRICK}" stroke-width="3">'
        + "".join(
            f'<rect x="{x}" y="{y}" width="56" height="28" rx="8"/>'
            for x, y in ((2, 2), (62, 2), (-28, 34), (32, 34), (92, 34))
        )
        + "</g></pattern>"
        "</defs>"
    )


LEGEND_ROWS = (
    ("line", "A passage, both ways"),
    ("oneway", "A way you cannot go back"),
    ("dotted", "A way that needs something: a door, a key, an action"),
    ("both", "Two arrows: the way there and the way back differ"),
    ("loop", "A loop: the passage comes back, or wraps round"),
    ("stub", "Leads off this map: where it goes"),
    ("ud", "U and D: up and down, not a compass point"),
    ("lit", "A room with its own light"),
    ("dark", "A dark room: bring a light"),
)


def _legend_height() -> float:
    return 66.0 + 30.0 * math.ceil(len(LEGEND_ROWS) / 2)


def _legend(x: float, y: float) -> str:
    height = _legend_height()
    out = [
        f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(LEGEND_W)}" height="{_n(height)}" rx="14" '
        f'fill="{PAPER}" stroke="{INK}" stroke-width="2.2"/>',
        f'<rect x="{_n(x + 8)}" y="{_n(y + 8)}" width="{_n(LEGEND_W - 16)}" '
        f'height="{_n(height - 16)}" rx="10" fill="none" stroke="{INK}" stroke-width="0.8"/>',
        _text(x + LEGEND_W / 2, y + 38, "Legend", 24, weight="bold"),
    ]
    per_column = math.ceil(len(LEGEND_ROWS) / 2)
    for index, (kind, text) in enumerate(LEGEND_ROWS):
        col, row = divmod(index, per_column)
        gx = x + 24 + col * 340
        gy = y + 72 + row * 30
        if kind in ("lit", "dark"):
            shape = f'x="{_n(gx)}" y="{_n(gy - 11)}" width="40" height="20" rx="2"'
            out.append(f'<rect {shape} fill="{BOX_FILL}" stroke="{INK}" stroke-width="1.6"/>')
            if kind == "dark":
                out.append(f'<rect {shape} fill="url(#dark)"/>')
        elif kind == "loop":
            out.append(
                f'<path d="{loop_path(gx, gy - 1, 1.0, 0.0)}" fill="none" stroke="{INK}" '
                'stroke-width="1.8" stroke-linecap="round"/>'
            )
        elif kind == "ud":
            out.append(_text(gx + 20, gy + 4, "U  D", 12, style="italic"))
        else:
            dash = (
                ' stroke-dasharray="1.5 6" stroke-width="3.4"'
                if kind == "dotted"
                else ' stroke-width="1.8"'
            )
            marker = {
                "oneway": ' marker-end="url(#arrow)"',
                "stub": ' marker-end="url(#arrow)"',
                "both": ' marker-start="url(#arrow)" marker-end="url(#arrow)"',
            }.get(kind, "")
            out.append(
                f'<line x1="{_n(gx + (6 if kind == "both" else 0))}" y1="{_n(gy - 1)}" '
                f'x2="{_n(gx + 40 - (6 if kind == "both" else 0))}" y2="{_n(gy - 1)}" '
                f'stroke="{INK}" stroke-linecap="round"{dash}{marker}/>'
            )
        out.append(_text(gx + 54, gy + 4, text, 12, anchor="start"))
    return "\n".join(out)


def _compass_rose(x: float, y: float) -> str:
    r = 38.0
    parts = [f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(r * 0.5)}" fill="none" stroke="{INK}"/>']
    for ux, uy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
        tip = (x + ux * r, y + uy * r)
        base = (x + ux * 9, y + uy * 9)
        left = (base[0] - uy * 6, base[1] + ux * 6)
        right = (base[0] + uy * 6, base[1] - ux * 6)
        parts.append(
            f'<polygon points="{_n(tip[0])},{_n(tip[1])} {_n(left[0])},{_n(left[1])} '
            f'{_n(right[0])},{_n(right[1])}" fill="{INK}"/>'
        )
    parts.append(_text(x, y - r - 6, "N", 14, weight="bold"))
    return "\n".join(parts)


def _page(canvas: Canvas, panel: Panel) -> str:
    content_w = canvas.x1 - canvas.x0
    content_h = canvas.y1 - canvas.y0
    width = max(content_w + 2 * PAD, LEGEND_W + 2 * PAD, 1000.0, len(panel.title) * 27 + 2 * PAD)
    title_h = 132.0
    legend_h = _legend_height()
    height = title_h + content_h + PAD + legend_h + PAD
    dx = (width - content_w) / 2 - canvas.x0
    dy = title_h - canvas.y0
    legend_x, legend_y = (width - LEGEND_W) / 2, title_h + content_h + PAD * 0.7
    legend = _legend(legend_x, legend_y)
    rose_x = (legend_x + LEGEND_W + width) / 2  # in the margin to the right of the legend
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_n(width)} {_n(height)}" '
        f'width="{_n(width)}" height="{_n(height)}" role="img" '
        f"aria-label={quoteattr(panel.title)}>",
        f"<title>{escape(panel.title)}</title>",
        _defs(),
        f'<rect width="{_n(width)}" height="{_n(height)}" fill="{PAPER}"/>',
        f'<rect width="{_n(width)}" height="{_n(height)}" fill="url(#stones)"/>',
        f'<rect x="12" y="12" width="{_n(width - 24)}" height="{_n(height - 24)}" fill="none" '
        f'stroke="{INK}" stroke-width="3"/>',
        _text(width / 2, 74, panel.title.upper(), 40, weight="bold"),
        _text(width / 2, 106, panel.subtitle, 17, style="italic"),
        _compass_rose(rose_x, legend_y + legend_h / 2 + 6),
        f'<g transform="translate({_n(dx)},{_n(dy)})">',
        *canvas.parts,
        "</g>",
        legend,
        _text(
            60,
            height - 28,
            "Phork: the Great Underground Empire",
            12,
            anchor="start",
            style="italic",
        ),
        "</svg>",
    ]
    return "\n".join(parts) + "\n"


def render_all(world: World, layout: Layout) -> dict[str, str]:
    """Every panel as SVG text, by file name."""
    return {f"{panel.id}.svg": render_panel(world, layout, panel) for panel in layout.panels}
