"""Walls, clear sizes, furniture, checks and quantities for an AI design suggestion (feature 3.7).

Pure functions with no Flask or database, so they are easy to test. Claude only suggests where the
rooms, doors and windows go; everything this file returns is worked out by BuildWise itself.

Units are feet. x runs along the front of the building, y from the front (road side) to the back,
and z is the height above the floor being drawn.
"""
from bisect import bisect_left
from collections import deque

OUTER = 10 / 12  # outer walls: 10", inside the footprint
INNER = 5 / 12  # inner walls: 5", half in each room
FLOOR_HEIGHT = 10.0
SLAB = 5 / 12
WALL_HEIGHT = FLOOR_HEIGHT - SLAB
CUT = 4.0  # plans show what a cut 4 ft above the floor would show
EPS = 0.02
BRICK_CUBIC_INCHES = 10 * 5 * 3.25  # one brick with mortar: 10" x 5" x 3 1/4"
RISERS = 18

MOVEMENT = {"door", "arch", "gate"}
LIGHT = {"window", "vent"}
FLAT_BEDROOMS = {"bedroom", "master_bedroom"}
NEEDS_WINDOW = {"bedroom", "master_bedroom", "parents_bedroom", "guest", "study", "prayer"}
MIN_AREA = {"bedroom": 100, "parents_bedroom": 100, "guest": 100, "master_bedroom": 140, "kitchen": 70, "bath": 30}
NO_TILES = {"parking", "stair", "generator", "pump", "electric"}
ALWAYS_ALLOWED = {"living", "dining", "kitchen", "bath", "bedroom", "master_bedroom", "passage", "lobby", "stair", "store", "balcony"}
# A door swings into the room that needs it most: baths, then bedrooms, and so on.
SWING_PRIORITY = {
    "bath": 5, "bedroom": 4, "master_bedroom": 4, "parents_bedroom": 4, "guest": 4, "servant": 4, "study": 4,
    "prayer": 4, "kitchen": 3, "store": 3, "electric": 3, "pump": 3, "generator": 3, "living": 2, "dining": 2,
    "lounge": 2, "balcony": 2,
}
# What fills each kind of opening, from the floor up: (kind, bottom, top).
OPENING_FILL = {
    "door": [("wall", 7.0, WALL_HEIGHT)],
    "arch": [("wall", 8.0, WALL_HEIGHT)],
    "window": [("wall", 0.0, 3.0), ("glass", 3.0, 7.0), ("wall", 7.0, WALL_HEIGHT)],
    "vent": [("wall", 0.0, 6.0), ("glass", 6.0, 7.5), ("wall", 7.5, WALL_HEIGHT)],
    "gate": [("wall", 8.5, WALL_HEIGHT)],
    "parapet": [("parapet", 0.0, 3.5)],
}
# The side of the plan that faces west, for each road side. Prayer mats face west (the qibla).
WEST_SIDE = {"south": "left", "north": "right", "east": "back", "west": "front"}


def r3(value):
    return round(value + 0.0, 3)


def feet_inches(feet, half="½"):
    """13.9583 becomes 13'-11½", to the nearest half inch."""
    inches = round(abs(feet) * 24) / 2
    whole_feet = int(inches // 12)
    rest = inches - whole_feet * 12
    text = f"{whole_feet}'-{int(rest)}"
    if rest - int(rest) >= 0.25:
        text += half
    return text + '"'


def size_text(width, length, half="½"):
    return f"{feet_inches(width, half)} x {feet_inches(length, half)}"


def room_rect(room):
    return room["x"], room["y"], room["x"] + room["width"], room["y"] + room["length"]


def opening_span(opening):
    start, end = sorted((opening["start"], opening["end"]))
    return opening["at"], start, end


# ---- Rectangles ----


def _grid(rects):
    """The cells of a grid made from the rectangles' edges, and which rectangles cover each cell."""
    xs = sorted({r3(v) for r in rects for v in (r[0], r[2])})
    ys = sorted({r3(v) for r in rects for v in (r[1], r[3])})
    cover = [[0] * max(len(ys) - 1, 0) for _ in range(max(len(xs) - 1, 0))]
    for x0, y0, x1, y1 in rects:
        for i in range(bisect_left(xs, r3(x0)), bisect_left(xs, r3(x1))):
            for j in range(bisect_left(ys, r3(y0)), bisect_left(ys, r3(y1))):
                cover[i][j] += 1
    return xs, ys, cover


def union_area(rects):
    rects = [r for r in rects if r[2] - r[0] > 1e-6 and r[3] - r[1] > 1e-6]
    if not rects:
        return 0.0
    xs, ys, cover = _grid(rects)
    return sum(
        (xs[i + 1] - xs[i]) * (ys[j + 1] - ys[j])
        for i in range(len(xs) - 1)
        for j in range(len(ys) - 1)
        if cover[i][j]
    )


def outline(rects):
    """The outline of the union of the rectangles, as closed loops of points (holes included)."""
    rects = [r for r in rects if r[2] - r[0] > 1e-6 and r[3] - r[1] > 1e-6]
    if not rects:
        return []
    xs, ys, cover = _grid(rects)
    filled = lambda i, j: 0 <= i < len(xs) - 1 and 0 <= j < len(ys) - 1 and cover[i][j] > 0
    edges = {}
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if not cover[i][j]:
                continue
            a, b, c, d = (xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])
            # Each edge keeps the filled area on its left, so outlines run anticlockwise.
            for start, end, neighbour in ((a, b, (i, j - 1)), (b, c, (i + 1, j)), (c, d, (i, j + 1)), (d, a, (i - 1, j))):
                if not filled(*neighbour):
                    edges.setdefault(start, []).append(end)
    loops = []
    while edges:
        start = next(iter(edges))
        loop, point = [start], start
        while True:
            ends = edges[point]
            end = ends.pop()
            if not ends:
                del edges[point]
            if end == start:
                break
            loop.append(end)
            point = end
            if point not in edges:
                break
        # Drop points in the middle of straight lines.
        simple = []
        for k, p in enumerate(loop):
            before, after = loop[k - 1], loop[(k + 1) % len(loop)]
            if (before[0] == p[0] == after[0]) or (before[1] == p[1] == after[1]):
                continue
            simple.append([r3(p[0]), r3(p[1])])
        if len(simple) >= 3:
            loops.append(simple)
    return loops


def _overlap(a, b):
    width = min(a[2], b[2]) - max(a[0], b[0])
    length = min(a[3], b[3]) - max(a[1], b[1])
    return width * length if width > EPS and length > EPS else 0.0


# ---- Where openings are ----


def locate(opening, rooms, width, depth):
    """Which rooms an opening joins: `low` is the room on its smaller x (or y) side, `high` the other.

    An opening on an outer wall has one room. `valid` is false when it does not sit on a real wall.
    """
    at, start, end = opening_span(opening)
    vertical = opening["orientation"] == "vertical"
    extent = depth if vertical else width
    low, high = [], []
    for index, room in enumerate(rooms):
        x0, y0, x1, y1 = room_rect(room)
        a0, a1, line_low, line_high = (y0, y1, x1, x0) if vertical else (x0, x1, y1, y0)
        if a0 - EPS <= start and end <= a1 + EPS:
            if abs(line_low - at) < EPS:
                low.append(index)
            if abs(line_high - at) < EPS:
                high.append(index)
    outer_low = abs(at) < EPS  # the left or front outer wall
    outer_high = abs(at - (width if vertical else depth)) < EPS
    inside = -EPS <= start and end <= extent + EPS and end - start > 0.1
    if outer_low or outer_high:
        rooms_inside = high if outer_low else low
        return {
            "outer": True,
            "valid": inside and len(rooms_inside) == 1,
            "low": None if outer_low else (rooms_inside[0] if rooms_inside else None),
            "high": (rooms_inside[0] if rooms_inside else None) if outer_low else None,
        }
    return {
        "outer": False,
        "valid": inside and len(low) == 1 and len(high) == 1,
        "low": low[0] if low else None,
        "high": high[0] if high else None,
    }


def _joined(place):
    return [i for i in (place["low"], place["high"]) if i is not None]


def _stair(rooms):
    return next((room for room in rooms if room["use"] == "stair"), None)


def analyse(design, width, depth):
    """Everything wrong with the layout itself, floor by floor. Used by errors() and check()."""
    floors = []
    single = len(design["floors"]) == 1
    ground_stair = _stair(design["floors"][0]["rooms"]) if design["floors"] else None
    for level, floor in enumerate(design["floors"]):
        rooms, openings = floor["rooms"], floor["openings"]
        report = {"name": floor["name"], "sized": [], "outside": [], "overlaps": [], "gaps": [], "floating": [],
                  "no_door": [], "unreachable": [], "no_entrance": False, "stair": None, "places": []}
        report["sized"] = [room["name"] for room in rooms if room["width"] <= 0.1 or room["length"] <= 0.1]
        rects = [room_rect(room) for room in rooms]
        for room, (x0, y0, x1, y1) in zip(rooms, rects):
            if x0 < -EPS or y0 < -EPS or x1 > width + EPS or y1 > depth + EPS:
                report["outside"].append(room["name"])
        for i in range(len(rooms)):
            for j in range(i + 1, len(rooms)):
                if _overlap(rects[i], rects[j]) > 0.25:
                    report["overlaps"].append((rooms[i]["name"], rooms[j]["name"]))
        report["gaps"] = _gaps(rects, width, depth)

        places = [locate(opening, rooms, width, depth) for opening in openings]
        report["places"] = places
        links = {index: set() for index in range(len(rooms))}
        outside = -1
        links[outside] = set()
        touched = set()
        for opening, place in zip(openings, places):
            if not place["valid"]:
                report["floating"].append(_describe(opening))
                continue
            if opening["kind"] not in MOVEMENT:
                continue
            joined = _joined(place)
            touched.update(joined)
            if place["outer"]:
                if level == 0:
                    links[joined[0]].add(outside)
                    links[outside].add(joined[0])
            else:
                links[joined[0]].add(joined[1])
                links[joined[1]].add(joined[0])
        report["no_door"] = [room["name"] for index, room in enumerate(rooms) if index not in touched]

        stairs = [index for index, room in enumerate(rooms) if room["use"] == "stair"]
        report["stair"] = rooms[stairs[0]] if stairs else None
        roots = set(stairs)
        if level == 0:
            roots.add(outside)
            if stairs and not single:
                report["no_entrance"] = stairs[0] not in _reach(links, {outside})
        if single and level == 0:
            roots = {outside}
        reached = _reach(links, roots)
        report["unreachable"] = [room["name"] for index, room in enumerate(rooms) if index not in reached]
        report["stair_moved"] = bool(
            level > 0 and ground_stair and report["stair"] and room_rect(report["stair"]) != room_rect(ground_stair)
            and any(abs(a - b) > EPS for a, b in zip(room_rect(report["stair"]), room_rect(ground_stair)))
        )
        floors.append(report)
    return floors


def _reach(links, roots):
    seen, queue = set(roots), deque(roots)
    while queue:
        for nxt in links.get(queue.popleft(), ()):
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def _gaps(rects, width, depth):
    """Uncovered parts of the footprint, as rough rectangles."""
    clipped = [(max(x0, 0), max(y0, 0), min(x1, width), min(y1, depth)) for x0, y0, x1, y1 in rects]
    xs = sorted({0.0, r3(width)} | {r3(v) for r in clipped for v in (r[0], r[2]) if 0 <= v <= width})
    ys = sorted({0.0, r3(depth)} | {r3(v) for r in clipped for v in (r[1], r[3]) if 0 <= v <= depth})
    cover = [[False] * (len(ys) - 1) for _ in range(len(xs) - 1)]
    for x0, y0, x1, y1 in clipped:
        if x1 - x0 <= 1e-6 or y1 - y0 <= 1e-6:
            continue
        for i in range(bisect_left(xs, r3(x0)), bisect_left(xs, r3(x1))):
            for j in range(bisect_left(ys, r3(y0)), bisect_left(ys, r3(y1))):
                cover[i][j] = True
    gaps, seen = [], set()
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            if cover[i][j] or (i, j) in seen:
                continue
            box, area, queue = [xs[i], ys[j], xs[i + 1], ys[j + 1]], 0.0, deque([(i, j)])
            seen.add((i, j))
            while queue:
                a, b = queue.popleft()
                area += (xs[a + 1] - xs[a]) * (ys[b + 1] - ys[b])
                box = [min(box[0], xs[a]), min(box[1], ys[b]), max(box[2], xs[a + 1]), max(box[3], ys[b + 1])]
                for n in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                    if 0 <= n[0] < len(xs) - 1 and 0 <= n[1] < len(ys) - 1 and not cover[n[0]][n[1]] and n not in seen:
                        seen.add(n)
                        queue.append(n)
            if area > 0.5:
                gaps.append({"box": [r3(v) for v in box], "area": round(area, 1)})
    return gaps


def _describe(opening):
    at, start, end = opening_span(opening)
    axis, other = ("x", "y") if opening["orientation"] == "vertical" else ("y", "x")
    return f"the {opening['kind']} at {axis} = {at:g} ({other} {start:g} to {end:g})"


def errors(design, width, depth):
    """The hard problems only, as short sentences to send back to Claude."""
    problems = []
    for report in analyse(design, width, depth):
        name = report["name"]
        for room in report["sized"]:
            problems.append(f"{name}: room '{room}' has no size.")
        for room in report["outside"]:
            problems.append(f"{name}: room '{room}' goes outside the {width:g} x {depth:g} ft footprint.")
        for a, b in report["overlaps"]:
            problems.append(f"{name}: rooms '{a}' and '{b}' overlap.")
        for gap in report["gaps"]:
            x0, y0, x1, y1 = gap["box"]
            problems.append(f"{name}: {gap['area']:g} sqft is not covered by any room, around x {x0:g}-{x1:g}, y {y0:g}-{y1:g}.")
        for text in report["floating"]:
            problems.append(f"{name}: {text} is not on a wall shared by two rooms or on an outer wall.")
        for room in report["unreachable"]:
            problems.append(f"{name}: room '{room}' cannot be reached from the stair through doors or openings.")
        if report["no_entrance"]:
            problems.append(f"{name}: there is no way in from outside to the stair.")
        if len(design["floors"]) > 1 and not report["stair"]:
            problems.append(f"{name}: there is no stair.")
        if report.get("stair_moved"):
            problems.append(f"{name}: the stair is not in the same place as on the ground floor.")
    return problems[:30]


# ---- Sizes ----


def clear_size(room, width, depth):
    """The room inside its walls: outer walls take 10", inner walls 2.5" (half of 5")."""
    x0, y0, x1, y1 = room_rect(room)
    left = OUTER if x0 <= EPS else INNER / 2
    right = OUTER if x1 >= width - EPS else INNER / 2
    front = OUTER if y0 <= EPS else INNER / 2
    back = OUTER if y1 >= depth - EPS else INNER / 2
    cx0, cy0, cx1, cy1 = x0 + left, y0 + front, x1 - right, y1 - back
    clear_width, clear_length = max(cx1 - cx0, 0), max(cy1 - cy0, 0)
    return {
        "x0": r3(cx0), "y0": r3(cy0), "x1": r3(cx1), "y1": r3(cy1),
        "width": r3(clear_width), "length": r3(clear_length), "area": round(clear_width * clear_length, 1),
        "text": size_text(clear_width, clear_length),
    }


# ---- Walls ----


def _merge(intervals):
    merged = []
    for a, b in sorted(intervals):
        if merged and a <= merged[-1][1] + EPS:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def wall_runs(rooms, width, depth):
    """Straight walls along every room edge, merged where rooms share a wall."""
    lines = {}
    for room in rooms:
        x0, y0, x1, y1 = room_rect(room)
        for orientation, at, a, b in (("vertical", x0, y0, y1), ("vertical", x1, y0, y1),
                                      ("horizontal", y0, x0, x1), ("horizontal", y1, x0, x1)):
            lines.setdefault((orientation, r3(at)), []).append((a, b))
    runs = []
    for (orientation, at), intervals in sorted(lines.items()):
        vertical = orientation == "vertical"
        size, extent = (width, depth) if vertical else (depth, width)
        if at < -EPS or at > size + EPS:
            continue
        for a, b in _merge(intervals):
            a, b = max(a, 0.0), min(b, extent)
            if b - a <= EPS:
                continue
            outer = abs(at) < EPS or abs(at - size) < EPS
            if outer:
                t0, t1 = (0.0, OUTER) if abs(at) < EPS else (size - OUTER, size)
            else:
                t0, t1 = at - INNER / 2, at + INNER / 2
                # Inner walls reach into the walls they meet, so corners close up.
                a, b = max(a - INNER / 2, 0.0), min(b + INNER / 2, extent)
            runs.append({"orientation": orientation, "at": at, "a": a, "b": b, "t0": t0, "t1": t1, "outer": outer})
    return runs


def _piece(run, u, v):
    if run["orientation"] == "vertical":
        return (run["t0"], u, run["t1"], v)
    return (u, run["t0"], v, run["t1"])


def _openings_on(run, openings):
    found = []
    for opening in openings:
        at, start, end = opening_span(opening)
        if opening["orientation"] == run["orientation"] and abs(at - run["at"]) < EPS:
            u, v = max(start, run["a"]), min(end, run["b"])
            if v - u > EPS:
                found.append((u, v, opening))
    return sorted(found, key=lambda item: item[0])


def walls(floor, width, depth):
    """Wall pieces in 3D, the plan cut at 4 ft, and the brickwork volume, for one floor."""
    pieces, cut, low, glazing, dashed = [], [], [], [], []
    volume = 0.0
    runs = wall_runs(floor["rooms"], width, depth)
    for run in runs:
        thickness = run["t1"] - run["t0"]
        solid, cursor = [], run["a"]
        for u, v, opening in _openings_on(run, floor["openings"]):
            if u > cursor:
                solid.append((cursor, u))
            cursor = max(cursor, v)
            kind = opening["kind"]
            for fill, z0, z1 in OPENING_FILL[kind]:
                pieces.append(_box(_piece(run, u, v), z0, z1, fill, run["outer"]))
            volume -= (v - u) * thickness * (WALL_HEIGHT - sum(z1 - z0 for f, z0, z1 in OPENING_FILL[kind] if f != "glass"))
            if kind in LIGHT:
                middle = (run["t0"] + run["t1"]) / 2
                for offset in (-thickness / 6, thickness / 6):
                    glazing.append(_line(run, u, v, middle + offset))
            elif kind == "parapet":
                low.append([r3(v) for v in _piece(run, u, v)])
            else:
                for face in (run["t0"], run["t1"]):
                    dashed.append(_line(run, u, v, face))
        if cursor < run["b"]:
            solid.append((cursor, run["b"]))
        for u, v in solid:
            rect = _piece(run, u, v)
            pieces.append(_box(rect, 0.0, WALL_HEIGHT, "wall", run["outer"]))
            cut.append(rect)
    volume += union_area([_piece(run, run["a"], run["b"]) for run in runs]) * WALL_HEIGHT
    return {
        "pieces": pieces,
        "plan": {"walls": outline(cut), "low": low, "glazing": glazing, "dashed": dashed},
        "volume": max(volume, 0.0),
        "runs": runs,
    }


def _box(rect, z0, z1, kind, outer=False):
    x0, y0, x1, y1 = rect
    return {"x0": r3(x0), "y0": r3(y0), "x1": r3(x1), "y1": r3(y1), "z0": r3(z0), "z1": r3(z1), "kind": kind, "outer": outer}


def _line(run, u, v, across):
    if run["orientation"] == "vertical":
        return [r3(across), r3(u), r3(across), r3(v)]
    return [r3(u), r3(across), r3(v), r3(across)]


# ---- Doors on the plan ----


def door_swings(floor, places, runs):
    """Each door as a hinge, the point it closes against, and the open position of its leaf."""
    rooms = floor["rooms"]
    swings = []
    for opening, place in zip(floor["openings"], places):
        if opening["kind"] != "door" or not place["valid"]:
            continue
        at, start, end = opening_span(opening)
        low, high = place["low"], place["high"]
        if low is None or (high is not None and _priority(rooms[high]) > _priority(rooms[low])):
            side, room = 1, high
        else:
            side, room = -1, low
        run = next((r for r in runs if r["orientation"] == opening["orientation"] and abs(r["at"] - at) < EPS), None)
        face = (run["t1"] if side > 0 else run["t0"]) if run else at
        size = end - start
        if opening["orientation"] == "vertical":
            hinge, closed, open_ = (face, start), (face, end), (face + side * size, start)
        else:
            hinge, closed, open_ = (start, face), (end, face), (start, face + side * size)
        swings.append({"hinge": [r3(v) for v in hinge], "closed": [r3(v) for v in closed],
                       "open": [r3(v) for v in open_], "width": r3(size), "room": room})
    return swings


def _priority(room):
    return SWING_PRIORITY.get(room["use"], 1)


# ---- Furniture ----

SIDES = ("front", "back", "left", "right")


class _Room:
    """Places boxes inside a room's clear area, keeping doors and windows free."""

    def __init__(self, room, clear, door_zones, windows, index):
        self.room, self.index = room, index
        self.x0, self.y0, self.x1, self.y1 = clear["x0"], clear["y0"], clear["x1"], clear["y1"]
        self.door_zones = door_zones
        self.windows = windows  # (side, start, end)
        self.placed = []

    def wall_length(self, side):
        return (self.x1 - self.x0) if side in ("front", "back") else (self.y1 - self.y0)

    def rect(self, side, offset, along, depth):
        if side == "front":
            return (self.x0 + offset, self.y0, self.x0 + offset + along, self.y0 + depth)
        if side == "back":
            return (self.x0 + offset, self.y1 - depth, self.x0 + offset + along, self.y1)
        if side == "left":
            return (self.x0, self.y0 + offset, self.x0 + depth, self.y0 + offset + along)
        return (self.x1 - depth, self.y0 + offset, self.x1, self.y0 + offset + along)

    def has_door(self, side):
        probe = self.rect(side, 0, self.wall_length(side), 0.5)
        return any(_overlap(probe, zone) > 0 for zone in self.door_zones)

    def has_window(self, side):
        return any(s == side for s, _, _ in self.windows)

    def window_zones(self):
        zones = []
        for side, start, end in self.windows:
            if side in ("front", "back"):
                zones.append(self.rect(side, start - self.x0, end - start, 1.5))
            else:
                zones.append(self.rect(side, start - self.y0, end - start, 1.5))
        return zones

    def fits(self, rect, tall):
        x0, y0, x1, y1 = rect
        if x0 < self.x0 - 1e-6 or y0 < self.y0 - 1e-6 or x1 > self.x1 + 1e-6 or y1 > self.y1 + 1e-6:
            return False
        blocked = self.door_zones + [item[0] for item in self.placed] + (self.window_zones() if tall else [])
        return all(_overlap(rect, other) <= 1e-6 for other in blocked)

    def add(self, rect, height, kind, label, z0=0.0):
        self.placed.append((rect, height, kind, label, z0))
        return rect

    def on_wall(self, sides, along, depth, height, kind, label, tall=False, align="center"):
        for side in sides:
            length = self.wall_length(side)
            if along > length:
                continue
            spare = length - along
            if align == "center":
                offsets = sorted({round(spare / 2 + k * 0.25 * sign, 3) for k in range(int(spare * 4) + 1) for sign in (1, -1)},
                                 key=lambda o: abs(o - spare / 2))
            else:
                offsets = [0.0, spare] + [k * 0.25 for k in range(1, int(spare * 4))]
            for offset in offsets:
                if -1e-6 <= offset <= spare + 1e-6:
                    rect = self.rect(side, offset, along, depth)
                    if self.fits(rect, tall):
                        return self.add(rect, height, kind, label), side, offset
        return None

    def anywhere(self, w, d, height, kind, label):
        cx, cy = (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2
        # Half-foot steps, coarser in very big rooms so the search stays quick.
        step = max(0.5, (self.x1 - self.x0) / 40, (self.y1 - self.y0) / 40)
        spots = []
        for size in ((w, d), (d, w)):
            for i in range(int((self.x1 - self.x0 - size[0]) / step) + 1):
                for j in range(int((self.y1 - self.y0 - size[1]) / step) + 1):
                    x0, y0 = self.x0 + i * step, self.y0 + j * step
                    spots.append((abs(x0 + size[0] / 2 - cx) + abs(y0 + size[1] / 2 - cy), (x0, y0, x0 + size[0], y0 + size[1])))
        for _, rect in sorted(spots, key=lambda s: s[0]):
            if self.fits(rect, False):
                return self.add(rect, height, kind, label)
        return None

    def sides_by(self, *, avoid_doors=True, avoid_windows=False):
        return sorted(SIDES, key=lambda s: ((self.has_door(s) if avoid_doors else 0),
                                            (self.has_window(s) if avoid_windows else 0), -self.wall_length(s)))

    def in_front(self, base, side, gap, w, d, height, kind, label):
        """A box in front of another one, such as a coffee table in front of a sofa."""
        x0, y0, x1, y1 = base
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if side == "front":
            rect = (cx - w / 2, y1 + gap, cx + w / 2, y1 + gap + d)
        elif side == "back":
            rect = (cx - w / 2, y0 - gap - d, cx + w / 2, y0 - gap)
        elif side == "left":
            rect = (x1 + gap, cy - w / 2, x1 + gap + d, cy + w / 2)
        else:
            rect = (x0 - gap - d, cy - w / 2, x0 - gap, cy + w / 2)
        if self.fits(rect, False):
            return self.add(rect, height, kind, label)
        return None

    def boxes(self):
        return [
            {"x0": r3(x0), "y0": r3(y0), "x1": r3(x1), "y1": r3(y1), "z0": r3(z0), "z1": r3(z0 + h), "kind": kind,
             "label": label, "room": self.index}
            for (x0, y0, x1, y1), h, kind, label, z0 in self.placed
        ]


def _bedroom(space, bed, size):
    placed = space.on_wall(space.sides_by(avoid_windows=True), size[0], size[1], 2.0, "bed", bed)
    if placed:
        rect, side, offset = placed
        for extra in (-1.5, size[0]):
            if 0 <= offset + extra and offset + extra + 1.5 <= space.wall_length(side):
                candidate = space.rect(side, offset + extra, 1.5, 1.5)
                if space.fits(candidate, False):
                    space.add(candidate, 2.0, "table", "Side table")
    space.on_wall(space.sides_by(avoid_windows=True), 5.0, 2.0, 7.0, "wardrobe", "Wardrobe", tall=True, align="corner")


def _living(space):
    placed = space.on_wall(space.sides_by(), 7.0, 3.0, 2.8, "sofa", "Sofa") or space.on_wall(space.sides_by(), 5.0, 3.0, 2.8, "sofa", "Sofa")
    if placed:
        rect, side, _ = placed
        space.in_front(rect, side, 1.5, 4.0, 2.0, 1.5, "table", "Coffee table")
        opposite = {"front": "back", "back": "front", "left": "right", "right": "left"}[side]
        space.on_wall([opposite], 5.0, 1.5, 1.8, "tv", "TV unit")


def _dining(space):
    long_x = (space.x1 - space.x0) >= (space.y1 - space.y0)
    for table, chairs_per_side in (((6.0, 3.5), 3), ((4.0, 3.0), 2)):
        tw, td = table if long_x else (table[1], table[0])
        group = (tw, td + 4.0) if long_x else (tw + 4.0, td)
        cx, cy = (space.x0 + space.x1) / 2, (space.y0 + space.y1) / 2
        for dx in (0, -0.5, 0.5, -1, 1, -1.5, 1.5, -2, 2):
            for dy in (0, -0.5, 0.5, -1, 1, -1.5, 1.5, -2, 2):
                gx0, gy0 = cx + dx - group[0] / 2, cy + dy - group[1] / 2
                outer = (gx0, gy0, gx0 + group[0], gy0 + group[1])
                if not space.fits(outer, False):
                    continue
                if long_x:
                    top = (gx0, gy0 + 2.0, gx0 + tw, gy0 + 2.0 + td)
                    seats = [(top[0] + (k + 0.5) * tw / chairs_per_side - 0.75, y) for k in range(chairs_per_side) for y in (gy0 + 0.25, top[3] + 0.25)]
                    chairs = [(x, y, x + 1.5, y + 1.5) for x, y in seats]
                else:
                    top = (gx0 + 2.0, gy0, gx0 + 2.0 + tw, gy0 + td)
                    seats = [(x, top[1] + (k + 0.5) * td / chairs_per_side - 0.75) for k in range(chairs_per_side) for x in (gx0 + 0.25, top[2] + 0.25)]
                    chairs = [(x, y, x + 1.5, y + 1.5) for x, y in seats]
                space.add(top, 2.5, "table", "Dining table")
                for chair in chairs:
                    space.add(chair, 3.0, "chair", "Chair")
                return


def _free_intervals(space, side, depth):
    length = space.wall_length(side)
    strip = space.rect(side, 0, length, depth)
    blocked = []
    for other in space.door_zones + [item[0] for item in space.placed]:
        if _overlap(strip, other) > 1e-6:
            if side in ("front", "back"):
                blocked.append((other[0] - space.x0, other[2] - space.x0))
            else:
                blocked.append((other[1] - space.y0, other[3] - space.y0))
    free, cursor = [], 0.0
    for a, b in sorted(blocked):
        if a > cursor:
            free.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < length:
        free.append((cursor, length))
    return [(a, b) for a, b in free if b - a >= 2.0]


def _kitchen(space):
    for side in space.sides_by()[:2]:
        for a, b in _free_intervals(space, side, 2.0):
            space.add(space.rect(side, a, b - a, 2.0), 3.0, "counter", "Counter")
    space.on_wall(space.sides_by(avoid_windows=True), 2.5, 2.5, 6.0, "fridge", "Fridge", tall=True, align="corner")


def _bath(space):
    corner = space.sides_by(avoid_windows=False)
    if space.x1 - space.x0 >= 5.5 and space.y1 - space.y0 >= 5.5:
        space.on_wall(corner, 3.0, 3.0, 0.3, "shower", "Shower", align="corner")
    space.on_wall(corner, 1.5, 2.33, 2.5, "wc", "WC", align="corner")
    space.on_wall(corner, 1.67, 1.5, 2.8, "basin", "Basin")


def _study(space):
    placed = space.on_wall(space.sides_by(), 4.0, 2.0, 2.5, "desk", "Desk")
    if placed:
        rect, side, _ = placed
        space.in_front(rect, side, 0.25, 1.5, 1.5, 3.0, "chair", "Chair")
    space.on_wall(space.sides_by(avoid_windows=True), 3.0, 1.0, 6.0, "shelf", "Bookshelf", tall=True, align="corner")


def _prayer(space, road_side):
    west = WEST_SIDE.get(road_side, "left")
    sides = [west] + [s for s in space.sides_by() if s != west]
    space.on_wall(sides, 2.33, 3.83, 0.05, "mat", "Prayer mat")
    space.on_wall(sides, 2.33, 3.83, 0.05, "mat", "Prayer mat")


def _parking(space, cars):
    across_x = space.y1 - space.y0 >= 16.5
    span = (space.x1 - space.x0) if across_x else (space.y1 - space.y0)
    slots = min(int((span + 0.5) // 8.5), cars)
    for k in range(slots):
        start = k * 8.5 + 1.25
        if across_x:
            rect = (space.x0 + start, space.y0 + 1.5, space.x0 + start + 6.0, space.y0 + 16.5)
        else:
            rect = (space.x0 + 1.5, space.y0 + start, space.x0 + 16.5, space.y0 + start + 6.0)
        if space.fits(rect, False):
            space.add(rect, 4.8, "car", "Car")


def _stair_steps(space, floor):
    """A dog-leg stair: two flights of 9 risers of 6⅔", 9" treads, a landing, and a 3 ft entrance."""
    along_y = (space.y1 - space.y0) >= (space.x1 - space.x0)
    a0, a1 = (space.y0, space.y1) if along_y else (space.x0, space.x1)
    w0, w1 = (space.x0, space.x1) if along_y else (space.y0, space.y1)
    # The entrance is the end nearest the stair's doors.
    doors = [((z[0] + z[2]) / 2, (z[1] + z[3]) / 2) for z in space.door_zones]
    middle = (a0 + a1) / 2
    near_start = not doors or sum((p[1] if along_y else p[0]) for p in doors) / len(doors) <= middle
    rise, tread, gap = FLOOR_HEIGHT / RISERS, 0.75, 0.33
    flight = (w1 - w0 - gap) / 2
    per_flight = RISERS // 2

    def box(p, q, side, top, kind, label):
        lo, hi = (w0, w0 + flight) if side == 0 else (w1 - flight, w1)
        p, q = (a0 + p, a0 + q) if near_start else (a1 - q, a1 - p)
        rect = (lo, p, hi, q) if along_y else (p, lo, q, hi)
        space.add(rect, top, kind, label)

    run = (per_flight - 1) * tread
    for k in range(1, per_flight):
        box(3 + (k - 1) * tread, 3 + k * tread, 0, k * rise, "step", "Step")
    landing = per_flight * rise
    length = a1 - a0
    lo, hi = (a0 + 3 + run, a1) if near_start else (a0, a1 - 3 - run)
    rect = (w0, lo, w1, hi) if along_y else (lo, w0, hi, w1)
    space.add(rect, landing, "landing", "Landing")
    for k in range(1, per_flight):
        box(3 + run - k * tread, 3 + run - (k - 1) * tread, 1, landing + k * rise, "step", "Step")
    return length


def furniture(floor, level, places, width, depth, brief):
    """Furniture boxes at real sizes, room by room."""
    rooms = floor["rooms"]
    zones = {index: [] for index in range(len(rooms))}
    windows = {index: [] for index in range(len(rooms))}
    for opening, place in zip(floor["openings"], places):
        if not place["valid"]:
            continue
        at, start, end = opening_span(opening)
        vertical = opening["orientation"] == "vertical"
        for index, toward in ((place["low"], -1), (place["high"], 1)):
            if index is None:
                continue
            side = ("left" if toward > 0 else "right") if vertical else ("front" if toward > 0 else "back")
            if opening["kind"] in ("door", "arch"):
                # 3 ft kept clear in front of every door, inside the room. Cars drive through gates.
                if vertical:
                    zones[index].append((at - 3.0, start, at, end) if toward < 0 else (at, start, at + 3.0, end))
                else:
                    zones[index].append((start, at - 3.0, end, at) if toward < 0 else (start, at, end, at + 3.0))
            elif opening["kind"] in LIGHT:
                windows[index].append((side, start, end))
    boxes = []
    cars = brief.get("carSpaces", 0) if level == 0 else 0
    for index, room in enumerate(rooms):
        if room["width"] <= 0.1 or room["length"] <= 0.1:
            continue
        clear = clear_size(room, width, depth)
        space = _Room(room, clear, zones[index], windows[index], index)
        use = room["use"]
        if use == "master_bedroom":
            _bedroom(space, "King bed", (6.33, 6.67))
            space.on_wall(space.sides_by(avoid_windows=True), 3.5, 1.5, 2.5, "table", "Dresser", align="corner")
        elif use in ("bedroom", "parents_bedroom", "guest"):
            _bedroom(space, "Queen bed", (5.0, 6.67))
        elif use == "servant":
            space.on_wall(space.sides_by(), 3.0, 6.25, 2.0, "bed", "Single bed", align="corner")
        elif use in ("living", "lounge"):
            _living(space)
        elif use == "dining":
            _dining(space)
        elif use == "kitchen":
            _kitchen(space)
        elif use == "bath":
            _bath(space)
        elif use == "study":
            _study(space)
        elif use == "prayer":
            _prayer(space, brief.get("roadSide", "south"))
        elif use == "parking":
            _parking(space, cars)
        elif use == "stair":
            _stair_steps(space, floor)
        elif use == "generator":
            space.anywhere(5.0, 3.0, 3.5, "machine", "Generator")
        elif use == "pump":
            space.anywhere(2.0, 2.0, 2.0, "machine", "Pump")
        elif use == "electric":
            space.on_wall(space.sides_by(), 2.0, 1.0, 5.0, "panel", "Electric panel", tall=True)
        elif use == "store":
            space.on_wall(space.sides_by(avoid_windows=True), 4.0, 1.5, 6.0, "shelf", "Shelves", tall=True, align="corner")
        boxes.extend(space.boxes())
    return boxes


# ---- Checks against the brief ----


def _parking_capacity(room):
    w, l = room["width"], room["length"]
    return max(int(w // 8.5) * int(l // 18), int(l // 8.5) * int(w // 18))


def check(design, brief, width, depth):
    """Checks of the layout and the brief: a list of {state: ok|no|warn|info, title, detail}."""
    reports = analyse(design, width, depth)
    floors = design["floors"]
    result = []

    def add(state, title, detail=""):
        result.append({"state": state, "title": title, "detail": detail})

    def listing(items, limit=6):
        items = list(items)
        return ", ".join(items[:limit]) + (f" and {len(items) - limit} more" if len(items) > limit else "")

    # The layout itself.
    cover = [f"{r['name']}: {', '.join(f'{a} and {b} overlap' for a, b in r['overlaps'])}" for r in reports if r["overlaps"]]
    cover += [f"{r['name']}: {sum(g['area'] for g in r['gaps']):g} sqft not covered" for r in reports if r["gaps"]]
    cover += [f"{r['name']}: {name} is outside the footprint" for r in reports for name in r["outside"]]
    add("no" if cover else "ok", "Rooms fill each floor exactly, without overlaps", listing(cover) or "No gaps or overlaps on any floor.")

    floating = [f"{r['name']}: {text}" for r in reports for text in r["floating"]]
    add("no" if floating else "ok", "Doors and windows sit on real walls", listing(floating) or "Every opening is on a shared or outer wall.")

    no_door = [f"{name} ({r['name']})" for r in reports for name in r["no_door"]]
    add("no" if no_door else "ok", "Every room has a door or opening", f"No way in: {listing(no_door)}." if no_door else "")

    unreachable = [f"{name} ({r['name']})" for r in reports for name in r["unreachable"]]
    entrance = [r["name"] for r in reports if r["no_entrance"]]
    if unreachable or entrance:
        detail = f"Cannot be reached: {listing(unreachable)}." if unreachable else ""
        if entrance:
            detail += " There is no way in from the street to the stair."
        add("no", "Every room can be reached from the stair", detail.strip())
    else:
        add("ok", "Every room can be reached from the stair")

    dark, kitchens, baths, inner_windows = [], [], [], []
    for level, (floor, report) in enumerate(zip(floors, reports)):
        light = {}
        for opening, place in zip(floor["openings"], report["places"]):
            if opening["kind"] not in LIGHT or not place["valid"]:
                continue
            joined = _joined(place)
            if place["outer"]:
                light.setdefault(joined[0], set()).add(opening["kind"])
                continue
            uses = [floor["rooms"][i]["use"] for i in joined]
            for index in joined:
                other = [u for i, u in zip(joined, uses) if i != index]
                if other and other[0] == "balcony":
                    light.setdefault(index, set()).add(opening["kind"])
            if "balcony" not in uses:
                inner_windows.append(f"{_describe(opening)} ({floor['name']})")
        for index, room in enumerate(floor["rooms"]):
            label = f"{room['name']} ({floor['name']})"
            if room["use"] in NEEDS_WINDOW and "window" not in light.get(index, set()):
                dark.append(label)
            elif room["use"] == "kitchen" and "window" not in light.get(index, set()):
                kitchens.append(label)
            elif room["use"] == "bath" and not light.get(index):
                baths.append(label)
    add("no" if dark else "ok", "Bedrooms, study, prayer and guest rooms have windows", f"No window: {listing(dark)}." if dark else "")
    if kitchens:
        add("warn", "Kitchens have a window", f"No window: {listing(kitchens)}.")
    if baths:
        add("warn", "Baths have a vent or window", f"No vent: {listing(baths)}. An exhaust fan will be needed.")
    if inner_windows:
        add("warn", "Windows are on outer walls", f"These face another room: {listing(inner_windows, 3)}.")

    small = []
    for floor in floors:
        for room in floor["rooms"]:
            need = MIN_AREA.get(room["use"])
            if need:
                area = clear_size(room, width, depth)["area"]
                if area < need:
                    small.append(f"{room['name']} ({floor['name']}) is {area:g} sqft, needs {need}")
    add("no" if small else "ok", "Rooms meet the minimum clear sizes", listing(small) if small else "Bedrooms 100 sqft, master bedroom 140, kitchen 70, bath 30.")

    if len(floors) > 1:
        moved = [r["name"] for r in reports if r.get("stair_moved")]
        missing = [r["name"] for r in reports if not r["stair"]]
        if moved or missing:
            detail = (f"Moved on {listing(moved)}. " if moved else "") + (f"Missing on {listing(missing)}." if missing else "")
            add("no", "The stair is in the same place on every floor", detail.strip())
        else:
            add("ok", "The stair is in the same place on every floor")
    stair = next((r["stair"] for r in reports if r["stair"]), None)
    if stair:
        short, long_ = sorted((stair["width"], stair["length"]))
        if not (7 - EPS <= short <= 8 + EPS) or long_ < 14 - EPS:
            add("warn", "The stair is 7 to 8 ft wide and at least 14 ft long", f"It is {stair['width']:g} x {stair['length']:g} ft.")

    # The brief.
    wanted_floors = brief["floors"]
    add("ok" if len(floors) == wanted_floors else "no", f"{wanted_floors} floor{'s' if wanted_floors > 1 else ''}",
        f"The design has {len(floors)}." if len(floors) != wanted_floors else "")

    per_floor = brief["flatsPerFloor"]
    flat_floors = [(floor, sum(room["use"] == "kitchen" for room in floor["rooms"])) for floor in floors]
    flat_floors = [(floor, count) for floor, count in flat_floors if count]
    flats = sum(count for _, count in flat_floors)
    wrong = [f"{floor['name']} has {count}" for floor, count in flat_floors if count != per_floor]
    if not flat_floors:
        add("no", f"{per_floor} flat{'s' if per_floor > 1 else ''} per floor", "No floor has a kitchen, so there are no flats.")
    else:
        add("no" if wrong else "ok", f"{per_floor} flat{'s' if per_floor > 1 else ''} per floor",
            listing(wrong) if wrong else f"{flats} flat{'s' if flats > 1 else ''} on {len(flat_floors)} floor{'s' if len(flat_floors) > 1 else ''}.")

    for key, uses, noun in (("bedrooms", FLAT_BEDROOMS, "bedroom"), ("baths", {"bath"}, "bath")):
        wanted = brief[key]
        problems, extra = [], []
        for floor, count in flat_floors:
            have = sum(room["use"] in uses for room in floor["rooms"])
            if have < wanted * count:
                problems.append(f"{floor['name']} has {have} for {count} flat{'s' if count > 1 else ''}")
            elif key == "bedrooms" and have > wanted * count:
                extra.append(f"{floor['name']} has {have}")
        title = f"{wanted} {noun}{'s' if wanted > 1 else ''} per flat"
        if problems:
            add("no", title, listing(problems))
        elif extra:
            add("warn", title, f"More than asked for: {listing(extra)}.")
        elif flat_floors:
            add("ok", title)

    cars = brief["carSpaces"]
    if cars:
        ground = floors[0]["rooms"] if floors else []
        capacity = sum(_parking_capacity(room) for room in ground if room["use"] == "parking")
        add("ok" if capacity >= cars else "no", f"{cars} car space{'s' if cars > 1 else ''}",
            f"Ground floor parking fits {capacity} car{'s' if capacity != 1 else ''} at 8.5 x 18 ft each.")

    for key, use, title in (("study", "study", "A study"), ("prayer", "prayer", "A prayer room"), ("guest", "guest", "A guest room")):
        if not brief.get(key):
            continue
        have = sum(room["use"] == use for floor in floors for room in floor["rooms"])
        need = max(flats, 1)
        if have >= need:
            add("ok", f"{title} in every flat" if need > 1 else title)
        elif have:
            add("warn", f"{title} in every flat", f"Only {have} of {need} flats have one.")
        else:
            add("no", title, "Not in the design.")

    if brief.get("parentsBedroom"):
        ground = floors[0] if floors else {"rooms": [], "openings": [], "name": "Ground floor"}
        rooms = [i for i, room in enumerate(ground["rooms"]) if room["use"] == "parents_bedroom"]
        if not rooms:
            add("no", "A parents' bedroom on the ground floor", "Not on the ground floor.")
        else:
            toilet = False
            for opening, place in zip(ground["openings"], reports[0]["places"]):
                joined = _joined(place)
                if opening["kind"] in MOVEMENT and place["valid"] and len(joined) == 2 and rooms[0] in joined:
                    other = joined[1] if joined[0] == rooms[0] else joined[0]
                    toilet = toilet or ground["rooms"][other]["use"] == "bath"
            add("ok" if toilet else "warn", "A parents' bedroom on the ground floor",
                "With its own toilet." if toilet else "It has no toilet of its own.")

    if brief.get("servant"):
        have = any(room["use"] == "servant" for floor in floors for room in floor["rooms"])
        add("ok" if have else "no", "A servant's room", "" if have else "Not in the design.")

    asked = set()
    if brief.get("study"):
        asked.add("study")
    if brief.get("prayer"):
        asked.add("prayer")
    if brief.get("guest"):
        asked.add("guest")
    if brief.get("parentsBedroom"):
        asked.add("parents_bedroom")
    if brief.get("servant"):
        asked.add("servant")
    if brief.get("carSpaces"):
        asked.add("parking")
    extra = sorted({room["name"] for floor in floors for room in floor["rooms"]
                    if room["use"] not in ALWAYS_ALLOWED | asked})
    if extra:
        add("info", "Rooms you did not ask for", f"Added: {listing(extra)}.")
    add("info", f"The front faces the road ({brief.get('roadSide', 'south')})",
        f"Footprint {feet_inches(width)} x {feet_inches(depth)}, {width * depth:g} sqft per floor.")
    return result


# ---- Quantities ----


def materials(design, built, brief):
    """Rough material quantities from the geometry, for comparing prices in the marketplace."""
    volume = sum(floor["volume"] for floor in built)
    bricks = int(round(volume * 1728 / BRICK_CUBIC_INCHES / 100) * 100)
    doors, windows, gates, glass, tiles, baths = {}, {}, 0, 0.0, 0.0, 0
    for floor, geometry in zip(design["floors"], built):
        for opening, place in zip(floor["openings"], geometry["places"]):
            if not place["valid"]:
                continue
            at, start, end = opening_span(opening)
            size = round((end - start) * 2) / 2
            if opening["kind"] == "door":
                doors[size] = doors.get(size, 0) + 1
            elif opening["kind"] == "window":
                windows[size] = windows.get(size, 0) + 1
                glass += (end - start) * 4.0
            elif opening["kind"] == "vent":
                glass += (end - start) * 1.5
            elif opening["kind"] == "gate":
                gates += 1
        for room in geometry["rooms"]:
            if room["use"] not in NO_TILES:
                tiles += room["clear"]["area"]
            baths += room["use"] == "bath"
    rows = [{
        "item": "Bricks", "quantity": bricks, "unit": "pcs", "search": "brick",
        "note": f"{volume:,.0f} cft of 10\" and 5\" walls; a brick with mortar is 10\" x 5\" x 3¼\"",
    }]
    for size, count in sorted(doors.items()):
        rows.append({"item": f"Door, {feet_inches(size)} wide", "quantity": count, "unit": "pcs", "search": "door", "note": "Frame and shutter"})
    for size, count in sorted(windows.items()):
        rows.append({"item": f"Window, {feet_inches(size)} wide", "quantity": count, "unit": "pcs", "search": "window", "note": "4 ft high, sill at 3 ft"})
    if glass:
        rows.append({"item": "Window glass", "quantity": round(glass), "unit": "sqft", "search": "glass", "note": "Windows and bath vents"})
    if gates:
        rows.append({"item": "Parking gate", "quantity": gates, "unit": "pcs", "search": "gate", "note": "Steel gate"})
    if tiles:
        pieces = int(-(-tiles * 1.05 // 4))
        rows.append({"item": "Floor tiles, 2 x 2 ft", "quantity": pieces, "unit": "pcs", "search": "tiles",
                     "note": f"{tiles:,.0f} sqft of clear floor plus 5% for cutting; not parking, stair or service rooms"})
    if baths:
        rows.append({"item": "Sanitaryware set", "quantity": baths, "unit": "sets", "search": "commode", "note": "WC, basin and shower, one set per bath"})
    return rows


# ---- Everything together ----


def build(design, brief):
    """The geometry the page, the 3D view and the DXF are drawn from."""
    width, depth = brief["width"], brief["depth"]
    built = []
    for level, floor in enumerate(design["floors"]):
        places = [locate(opening, floor["rooms"], width, depth) for opening in floor["openings"]]
        wall = walls(floor, width, depth)
        rooms = []
        for index, room in enumerate(floor["rooms"]):
            clear = clear_size(room, width, depth)
            rooms.append({
                "index": index, "name": room["name"], "use": room["use"],
                "x": r3(room["x"]), "y": r3(room["y"]), "width": r3(room["width"]), "length": r3(room["length"]),
                "area": round(room["width"] * room["length"], 1), "clear": clear,
                "grid": size_text(room["width"], room["length"]),
            })
        front = sorted({0.0, r3(width)} | {r3(v) for room in floor["rooms"] if room["y"] <= EPS
                                            for v in (room["x"], room["x"] + room["width"]) if 0 <= v <= width})
        left = sorted({0.0, r3(depth)} | {r3(v) for room in floor["rooms"] if room["x"] <= EPS
                                           for v in (room["y"], room["y"] + room["length"]) if 0 <= v <= depth})
        built.append({
            "name": floor["name"], "level": level, "rooms": rooms, "walls": wall["pieces"],
            "plan": wall["plan"] | {"doors": door_swings(floor, places, wall["runs"])},
            "furniture": furniture(floor, level, places, width, depth, brief),
            "dims": {"front": front, "left": left}, "volume": wall["volume"], "places": places,
        })
    count = lambda kind: sum(o["kind"] == kind for floor in design["floors"] for o in floor["openings"])
    geometry = {
        "width": width, "depth": depth, "floorHeight": FLOOR_HEIGHT, "wallHeight": r3(WALL_HEIGHT), "slab": r3(SLAB),
        "roadSide": brief.get("roadSide", "south"),
        "totals": {
            "builtArea": round(width * depth * len(design["floors"])),
            "rooms": sum(len(floor["rooms"]) for floor in design["floors"]),
            "doors": count("door"), "windows": count("window"),
        },
        "materials": materials(design, built, brief),
    }
    for floor in built:
        floor.pop("volume")
        floor.pop("places")
    geometry["floors"] = built
    return geometry
