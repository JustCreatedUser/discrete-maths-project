"""Types, constants and the AppState TypedDict. No logic."""

from typing import Any, Literal, TypedDict

LatLon = tuple[float, float]  # (lat, lon) in degrees
Edge = tuple[int, int]  # pair of linked tower indeces, (first, second), first < second
Colouring = dict[int, int]  # tower's index -> channel index in visuals
Status = Literal["solved", "uncolourable", "step_limit"]
Step = tuple[Literal["assign", "unassign"], int, int]

NUM_COLOURS = 3  # channels are like colours
MAX_STEPS = 20_000  # cannot redraw towers more than this
EARTH_RADIUS_KM = 6371.0088

DEFAULT_FILE = "towers_kyiv.csv"
COORD_DECIMALS = (
    6  # limit coordinates precision when saving in output .csv, ~0.1 m error
)
DEFAULT_RADIUS_KM = 3.0
RADIUS_MIN_KM, RADIUS_MAX_KM, RADIUS_STEP_KM = 0.5, 12.0, 0.1  # config for slider
STEP_DELAY_MS = 200
POLL_MS = 100  # Ctrl+C flag poll interval

WINDOW_GEOMETRY = "1200x760"
SIDEBAR_WIDTH, CORNER_RADIUS, PAD = 220, 10, 10

CHANNEL_NAMES = ("1", "6", "11")  # 2.4 GHz non-overlapping channels, index = colour
CHANNEL_VISUALS: list[tuple[str, str]] = [
    ("1 channel", "#E69F00"),
    ("6 channel", "#0072B2"),
    ("11 channel", "#CC79A7"),
]
UNCOLOURED = "#7F7F7F"
EDGE_COLOUR, EDGE_WIDTH = "#333333", 3
CIRCLE_COLOUR, CIRCLE_WIDTH, CIRCLE_SEGMENTS = "#0072B2", 3, 36  # coverage, radius R/2
AppState = TypedDict(
    "AppState",
    {
        "names": list[str],
        "pos": list[LatLon],
        "old": list[int | None],
        "next_id": int,  # for unique names of added towers,
        "radius_km": float,
        "edges": list[Edge],
        "steps": list[Step],
        "final": Colouring | None,
        "status": Status | None,
        "step_idx": int,
        "current": Colouring,
        "playing": bool,
        "after_id": str | None,
        "markers": list[Any],
        "paths": list[Any],
        "circles": list[Any],
        "sigint": bool,
        "root": Any,
        "map_widget": Any,
        "status_label": Any,
        "play_button": Any,
        "radius_slider": Any,
        "radius_label": Any,
    },
)
