"""Pure logic (no GUI imports). Test with: python -m doctest -v logic.py"""

import csv
import io
import json
import math
from pathlib import Path

from states import (
    CHANNEL_NAMES,
    COORD_DECIMALS,
    EARTH_RADIUS_KM,
    MAX_STEPS,
    NUM_COLOURS,
    Colouring,
    Edge,
    LatLon,
    Status,
    Step,
)


def parse_channel(text: str | None) -> int | None:
    """Channel name (1/6/11 or '1 channel' etc.) -> index 0-2; blank -> None.

    >>> [parse_channel(t) for t in ("1", " 6 ", "11 channel", "", None)]
    [0, 1, 2, None, None]
    >>> parse_channel("3")
    Traceback (most recent call last):
    ...
    ValueError: unknown channel '3' (use 1, 6, 11)
    """
    t = (text or "").strip().lower()
    if t.endswith("channel"):
        t = t[: -len("channel")].strip()
    if t in CHANNEL_NAMES:
        return CHANNEL_NAMES.index(t)
    if t:
        raise ValueError(f"unknown channel {t!r} (use {', '.join(CHANNEL_NAMES)})")
    return None


def load_towers(path: str | Path) -> tuple[list[str], list[LatLon], list[int | None]]:
    """Read ``name,lat,lon[,channel]`` CSV -> (names, positions, original channels).

    The channel column is optional; blank means "free".
    Raises ValueError on bad coordinates, missing names, duplicate coordinates, duplicate names, or unknown channels.
    """
    names: list[str] = []
    pos: list[LatLon] = []
    old: list[int | None] = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name = row["name"].strip()
            if not name:
                raise ValueError("empty tower name")
            if name in names:
                raise ValueError("tower name has several occurrences")
            lat, lon = float(row["lat"]), float(row["lon"])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError(f"{name}: bad lat/lon ({lat}, {lon})")
            if (lat, lon) in pos:
                raise ValueError(f"{name}: duplicate coordinates with another tower: {names[pos.index((lat, lon))]}")
            names.append(name)
            pos.append((lat, lon))
            old.append(parse_channel(row.get("channel")))
    return names, pos, old


def towers_csv(names: list[str], pos: list[LatLon], old: list[int | None]) -> str:
    """CSV text that load_towers reads back (names quoted if needed). The channel
    column is written only if some tower has an original channel.

    >>> print(towers_csv(["Maidan", "Hill, top"], [(50.4501, 30.5234), (1.0, 2.0)], [0, None]), end="")
    name,lat,lon,channel
    Maidan,50.450100,30.523400,1
    "Hill, top",1.000000,2.000000,
    >>> towers_csv(["A"], [(1.0, 2.0)], [None]).splitlines()[0]
    'name,lat,lon'
    """
    with_channel = any(c is not None for c in old)
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["name", "lat", "lon"] + ["channel"] * with_channel)
    for n, (la, lo), c in zip(names, pos, old):
        w.writerow(
            [n, f"{la:.{COORD_DECIMALS}f}", f"{lo:.{COORD_DECIMALS}f}"]
            + ([CHANNEL_NAMES[c] if c is not None else ""] if with_channel else [])
        )
    return out.getvalue()


def colouring_json(
    names: list[str],
    col: Colouring,
    radius_km: float,
    channel_names: list[str] | tuple[str, ...],
) -> str:
    """Serialize tower channel assignments as JSON.

    >>> print(colouring_json(["A", "B"], {0: 0, 1: 2}, 3.0, ("1", "6", "11")))
    {"radius_km": 3.0, "towers": {"A": "1", "B": "11"}}
    """
    towers = {n: channel_names[col[i]] for i, n in enumerate(names)}
    return json.dumps({"radius_km": radius_km, "towers": towers}, ensure_ascii=False)


def haversine_km(a: LatLon, b: LatLon) -> float:
    """Great-circle distance in km.

    >>> round(haversine_km((0.0, 0.0), (0.0, 1.0)), 1)
    111.2
    """
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(h)))


def circle_points(c: LatLon, radius_km: float, n: int) -> list[LatLon]:
    """Vertices of a geodesic circle, for ``set_polygon``.

    >>> pts = circle_points((50.45, 30.52), 1.5, 8)
    >>> len(pts), all(abs(haversine_km((50.45, 30.52), p) - 1.5) < 1e-9 for p in pts)
    (8, True)
    """
    lat1, lon1, d = math.radians(c[0]), math.radians(c[1]), radius_km / EARTH_RADIUS_KM
    pts = []
    for b in (2 * math.pi * k / n for k in range(n)):
        lat2 = math.asin(
            math.sin(lat1) * math.cos(d) + math.cos(lat1) * math.sin(d) * math.cos(b)
        )
        lon2 = lon1 + math.atan2(
            math.sin(b) * math.sin(d) * math.cos(lat1),
            math.cos(d) - math.sin(lat1) * math.sin(lat2),
        )
        pts.append((math.degrees(lat2), math.degrees(lon2)))
    return pts


def build_edges(pos: list[LatLon], radius_km: float) -> list[Edge]:
    """Unit disk graph: link i < j iff distance <= radius_km.

    >>> pos = [(0.0, 0.0), (0.0, 0.01), (0.0, 0.03)]     # ~1.11 km, then ~2.22 km
    >>> build_edges(pos, 1.2), build_edges(pos, 3.5)
    ([(0, 1)], [(0, 1), (0, 2), (1, 2)])
    """
    return [
        (i, j)
        for i in range(len(pos))
        for j in range(i + 1, len(pos))
        if haversine_km(pos[i], pos[j]) <= radius_km
    ]


def solve(
    n: int,
    edges: list[Edge],
    record: bool = True,
    k: int = NUM_COLOURS,
    max_steps: int = MAX_STEPS,
    forbidden: list[int | None] | None = None,
) -> tuple[list[Step], Colouring | None, Status]:
    """Colour the graph by backtracking, visiting high-degree vertices first.

    >>> solve(3, [(0, 1), (1, 2), (0, 2)], record=False)
    ([], {0: 0, 1: 1, 2: 2}, 'solved')
    >>> k4 = [(i, j) for i in range(4) for j in range(i + 1, 4)]
    >>> solve(4, k4)[2]
    'uncolourable'
    >>> solve(4, k4, max_steps=5)[2]
    'step_limit'
    >>> tri = [(0, 1), (1, 2), (0, 2)]
    >>> solve(3, tri, forbidden=[0, 1, 2])[1]
    {0: 1, 1: 2, 2: 0}
    """
    adj: list[set[int]] = [set() for _ in range(n)]
    for i, j in edges:
        adj[i].add(j)
        adj[j].add(i)

    order = sorted(range(n), key=lambda v: (-len(adj[v]), v))
    col: Colouring = {}
    steps: list[Step] = []
    budget = max_steps

    def bt(i: int) -> Status:
        nonlocal budget
        if i == len(order):
            return "solved"

        v = order[i]
        for c in range(k):
            if forbidden and forbidden[v] == c:
                continue
            if any(col.get(u) == c for u in adj[v]):
                continue
            if budget <= 0:
                return "step_limit"

            budget -= 1
            col[v] = c
            if record:
                steps.append(("assign", v, c))

            result = bt(i + 1)
            if result != "uncolourable":
                return result

            del col[v]
            if record:
                steps.append(("unassign", v, c))

        return "uncolourable"

    status = bt(0)
    return steps, (dict(col) if status == "solved" else None), status

def max_colorable_radius(
    pos: list[LatLon], forbidden: list[int | None] | None = None
) -> tuple[float, float | None, Status]:
    """Colourability is monotone in R, so binary-search the sorted pairwise
    distances. Returns (r_ok, r_fail, status): every R in [r_ok, r_fail) works.
    ``forbidden`` as in solve(); the answer stays monotone (more edges, same lists).

    >>> sq = [(0.0, 0.0), (0.0, 0.01), (0.01, 0.0), (0.01, 0.01)]   # K4 needs diagonals
    >>> ok, fail, st = max_colorable_radius(sq); round(ok, 2), round(fail, 2), st
    (1.11, 1.57, 'solved')
    >>> max_colorable_radius(sq, forbidden=[0, 1, 2, 0])[:2] == (ok, fail)   # K4 still needs 4
    True
    """
    n = len(pos)
    _, _, initial = solve(n, build_edges(pos, 0.0), record=False, forbidden=forbidden)
    if initial != "solved":
        return 0.0, 0.0, initial
    dists = [0.0] + sorted(
        {haversine_km(pos[i], pos[j]) for i in range(n) for j in range(i + 1, n)}
    )
    lo, hi = 0, len(dists)  # dists[lo] colourable, dists[hi] not (or past end)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        _, _, st = solve(
            n, build_edges(pos, dists[mid]), record=False, forbidden=forbidden
        )
        if st == "step_limit":
            return dists[lo], dists[mid], st
        lo, hi = (mid, hi) if st == "solved" else (lo, mid)
    return dists[lo], (dists[hi] if hi < len(dists) else None), "solved"
