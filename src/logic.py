"""Pure logic (no GUI imports). Test with: python -m doctest -v logic.py"""

import csv
import io
import json
from pathlib import Path

from states import (
    COORD_DECIMALS,
    MAX_STEPS,
    NUM_COLOURS,
    Colouring,
    Edge,
    LatLon,
    Status,
    Step,
)


def load_towers(path: str | Path) -> tuple[list[str], list[LatLon]]:
    """Read a ``name,lat,lon`` CSV; raises ValueError on bad coordinates."""
    names, pos = [], []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lat, lon = float(row["lat"]), float(row["lon"])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError(f"{row['name']}: bad lat/lon ({lat}, {lon})")
            names.append(row["name"].strip())
            pos.append((lat, lon))
    return names, pos


def towers_csv(names: list[str], pos: list[LatLon]) -> str:
    """``name,lat,lon`` CSV text that load_towers reads back (names are quoted if needed).

    >>> print(towers_csv(["Maidan", "Hill, top"], [(50.4501, 30.5234), (1.0, 2.0)]), end="")
    name,lat,lon
    Maidan,50.450100,30.523400
    "Hill, top",1.000000,2.000000
    """
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["name", "lat", "lon"])
    w.writerows(
        [n, f"{la:.{COORD_DECIMALS}f}", f"{lo:.{COORD_DECIMALS}f}"]
        for n, (la, lo) in zip(names, pos)
    )
    return out.getvalue()


def colouring_json(
    names: list[str],
    col: Colouring,
    radius_km: float,
    colour_names: list[tuple[str, str]],
) -> str:
    """
    Format current colors of towers as json
    >>> print(colouring_json(["A", "B"], {0: 0, 1: 2}, 3.0, [("1", "x"), ("6", "y"), ("11", "z")]))
    {"radius_km": 3.0, "towers": {"A": "1", "B": "11"}}
    """
    towers = {n: colour_names[col[i]][0] for i, n in enumerate(names)}
    return json.dumps({"radius_km": radius_km, "towers": towers}, ensure_ascii=False)


def write_colouring_json(
    path: str,
    names: list[str],
    col: Colouring,
    radius_km: float,
    colour_names: list[tuple[str, str]],
) -> None:
    """
    Write channels distribution like "colors" to output file
    """
    text = colouring_json(names, col, radius_km, colour_names)
    _ = Path(path).write_text(text, encoding="utf-8")


def haversine_km(a: LatLon, b: LatLon) -> float:
    """Great-circle distance in km.
    TODO
    """
    return 10


def circle_points(c: LatLon, radius_km: float, n: int) -> list[LatLon]:
    """Vertices of a geodesic circle, for ``set_polygon``.
    TODO
    """
    return []


def build_edges(pos: list[LatLon], radius_km: float) -> list[Edge]:
    """Unit disk graph: link i < j iff distance <= radius_km.
    TODO
    """
    return []


def solve(
    n: int,
    edges: list[Edge],
    record: bool = True,
    k: int = NUM_COLOURS,
    max_steps: int = MAX_STEPS,
) -> tuple[list[Step], Colouring | None, Status]:
    """Backtracking k-colouring, highest degree first. With ``record`` it also
    returns every assign/unassign delta for the animation.
    TODO
    """
    return [], None, "uncolourable"
