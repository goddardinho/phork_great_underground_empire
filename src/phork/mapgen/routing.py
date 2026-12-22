"""Routes the lines of a busy panel at right angles, round the rooms.

Each line leaves a room by a given side and arrives at another by a given side. The rooms sit on
a grid, and the gaps between the rows and columns are the channels a line may run along. For
every line a few hundred paths of straight runs are tried, and the cheapest one that keeps
clear of every room is kept: short, with few bends, and crossing and overlapping the lines
already placed as little as it can.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

Point = tuple[float, float]
Side = tuple[int, int]  # (0, -1) north, (1, 0) east, (0, 1) south, (-1, 0) west

CLEARANCE = 6.0  # how near a run may come to a room it is not meant for
LANES = (-9.0, 0.0, 9.0)  # side by side runs along one channel
BEND = 28.0
CROSSING = 90.0
OVERLAP = 1500.0


@dataclass(frozen=True)
class Wire:
    key: tuple[str, str]
    a: str
    b: str
    side_a: Side
    side_b: Side


def _slots(
    centers: dict[str, Point], wires: list[Wire], half: Point
) -> dict[tuple[tuple[str, str], str], float]:
    """Where along its side each line leaves a room, so lines on one side do not coincide."""
    ends: dict[tuple[str, Side], list[tuple[float, tuple[str, str], str]]] = {}
    for wire in wires:
        for room, side, other in (
            (wire.a, wire.side_a, wire.b),
            (wire.b, wire.side_b, wire.a),
        ):
            along = centers[other][0] if side[0] == 0 else centers[other][1]
            ends.setdefault((room, side), []).append((along, wire.key, room))
    offsets: dict[tuple[tuple[str, str], str], float] = {}
    for (_room, side), items in ends.items():
        items.sort()
        width = half[0] if side[0] == 0 else half[1]
        step = min(20.0 if side[0] == 0 else 11.0, (width - 8) * 2 / max(1, len(items)))
        for index, (_, key, owner) in enumerate(items):
            offsets[(key, owner)] = (index - (len(items) - 1) / 2) * step
    return offsets


def _hits(p: Point, q: Point, box: tuple[float, float, float, float]) -> bool:
    """Does the axis-aligned run p-q touch the box (x0, y0, x1, y1)?"""
    x0, y0, x1, y1 = box
    lo_x, hi_x = min(p[0], q[0]), max(p[0], q[0])
    lo_y, hi_y = min(p[1], q[1]), max(p[1], q[1])
    return hi_x > x0 and lo_x < x1 and hi_y > y0 and lo_y < y1


def _simplify(points: list[Point]) -> list[Point]:
    out: list[Point] = []
    for point in points:
        if out and abs(out[-1][0] - point[0]) < 0.01 and abs(out[-1][1] - point[1]) < 0.01:
            continue
        out.append(point)
    index = 1
    while index < len(out) - 1:
        a, b, c = out[index - 1], out[index], out[index + 1]
        if (abs(a[0] - b[0]) < 0.01 and abs(b[0] - c[0]) < 0.01) or (
            abs(a[1] - b[1]) < 0.01 and abs(b[1] - c[1]) < 0.01
        ):
            del out[index]
        else:
            index += 1
    return out


def _clash(p: Point, q: Point, r: Point, s: Point) -> float:
    """The cost of the run p-q meeting the run r-s: crossing it, or running along it."""
    p_vertical = abs(p[0] - q[0]) < 0.01
    r_vertical = abs(r[0] - s[0]) < 0.01
    if p_vertical == r_vertical:
        axis = 0 if p_vertical else 1
        if abs(p[axis] - r[axis]) > 4:
            return 0.0
        other = 1 - axis
        lo = max(min(p[other], q[other]), min(r[other], s[other]))
        hi = min(max(p[other], q[other]), max(r[other], s[other]))
        return OVERLAP if hi - lo > 4 else 0.0
    vertical, horizontal = ((p, q), (r, s)) if p_vertical else ((r, s), (p, q))
    x = vertical[0][0]
    y = horizontal[0][1]
    if min(horizontal[0][0], horizontal[1][0]) < x < max(
        horizontal[0][0], horizontal[1][0]
    ) and min(vertical[0][1], vertical[1][1]) < y < max(vertical[0][1], vertical[1][1]):
        return CROSSING
    return 0.0


def route_wires(
    centers: dict[str, Point],
    wires: list[Wire],
    box: Point,
    gap: float,
    cell: Point,
) -> dict[tuple[str, str], list[Point]]:
    """The route of every wire, from the side of one room to the side of another."""
    half = (box[0] / 2, box[1] / 2)
    boxes = {
        room: (
            x - half[0] - CLEARANCE,
            y - half[1] - CLEARANCE,
            x + half[0] + CLEARANCE,
            y + half[1] + CLEARANCE,
        )
        for room, (x, y) in centers.items()
    }
    xs = sorted(
        {
            x + sign * cell[0] / 2 + lane
            for x in {x for x, _ in centers.values()}
            for sign in (-1, 1)
            for lane in LANES
        }
    )
    ys = sorted(
        {
            y + sign * cell[1] / 2 + lane
            for y in {y for _, y in centers.values()}
            for sign in (-1, 1)
            for lane in LANES
        }
    )
    offsets = _slots(centers, wires, half)

    def anchor(wire: Wire, room: str, side: Side) -> tuple[Point, Point]:
        cx, cy = centers[room]
        shift = offsets[(wire.key, room)]
        if side[0] == 0:
            edge = (cx + shift, cy + side[1] * half[1])
        else:
            edge = (cx + side[0] * half[0], cy + shift)
        return edge, (edge[0] + side[0] * gap, edge[1] + side[1] * gap)

    placed: list[tuple[Point, Point]] = []
    routes: dict[tuple[str, str], list[Point]] = {}

    def order(wire: Wire) -> float:
        (ax, ay), (bx, by) = centers[wire.a], centers[wire.b]
        return abs(ax - bx) + abs(ay - by)

    for wire in sorted(wires, key=order):
        edge_a, out_a = anchor(wire, wire.a, wire.side_a)
        edge_b, out_b = anchor(wire, wire.b, wire.side_b)
        candidates: list[list[Point]] = [
            [out_a, (out_b[0], out_a[1]), out_b],
            [out_a, (out_a[0], out_b[1]), out_b],
            [out_a, out_b],
        ]
        candidates += [[out_a, (x, out_a[1]), (x, out_b[1]), out_b] for x in xs]
        candidates += [[out_a, (out_a[0], y), (out_b[0], y), out_b] for y in ys]
        for x, y in itertools.product(xs, ys):
            candidates.append([out_a, (x, out_a[1]), (x, y), (out_b[0], y), out_b])
            candidates.append([out_a, (out_a[0], y), (x, y), (x, out_b[1]), out_b])
        best: tuple[float, list[Point]] | None = None
        for candidate in candidates:
            path = _simplify([edge_a, *candidate, edge_b])
            if len(path) < 2 or any(
                abs(p[0] - q[0]) > 0.01 and abs(p[1] - q[1]) > 0.01
                for p, q in zip(path, path[1:], strict=False)
            ):
                continue
            first = (path[1][0] - path[0][0], path[1][1] - path[0][1])
            last = (path[-2][0] - path[-1][0], path[-2][1] - path[-1][1])
            if first[0] * wire.side_a[0] + first[1] * wire.side_a[1] <= 0:
                continue
            if last[0] * wire.side_b[0] + last[1] * wire.side_b[1] <= 0:
                continue
            runs = list(zip(path, path[1:], strict=False))
            blocked = False
            for index, (p, q) in enumerate(runs):
                for room, rect in boxes.items():
                    own = (index == 0 and room == wire.a) or (
                        index == len(runs) - 1 and room == wire.b
                    )
                    if own:
                        continue
                    if _hits(p, q, rect):
                        blocked = True
                        break
                if blocked:
                    break
            if blocked:
                continue
            cost = sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in runs)
            cost += BEND * (len(runs) - 1)
            cost += sum(_clash(p, q, r, s) for p, q in runs for r, s in placed)
            if best is None or cost < best[0]:
                best = (cost, path)
        path = best[1] if best else [edge_a, edge_b]
        routes[wire.key] = path
        placed.extend(zip(path, path[1:], strict=False))
    return routes
