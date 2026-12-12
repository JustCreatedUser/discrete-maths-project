"""Cell towers on a map, 3-coloured (2.4 GHz channels 1, 6, 11) by animated backtracking (customtkinter).

Usage:  python src/main.py map [-f towers.csv] [-r RADIUS_KM]

Input CSV: name,lat,lon[,channel]  (channel = 1/6/11, the current channel).
Task: assign EVERY tower a new 2.4 GHz channel (1, 6, 11), different from its
original one, such that linked towers differ; or report that this is impossible.

Towers are linked iff haversine distance <= R (unit disk graph), i.e. iff
their R/2 coverage circles overlap. The solver records assign/unassign deltas
(never trying a tower's original channel); tick() replays them on the markers.
"""

import argparse
import signal
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog
from typing import Any

import customtkinter as ctk
import tkintermapview

from logic import (
    build_edges,
    circle_points,
    colouring_json,
    haversine_km,
    load_towers,
    max_colorable_radius,
    solve,
    towers_csv,
)
from states import (
    CHANNEL_NAMES,
    CHANNEL_VISUALS,
    CIRCLE_COLOUR,
    CIRCLE_SEGMENTS,
    CIRCLE_WIDTH,
    CORNER_RADIUS,
    DEFAULT_FILE,
    DEFAULT_RADIUS_KM,
    EDGE_COLOUR,
    EDGE_WIDTH,
    PAD,
    POLL_MS,
    RADIUS_MAX_KM,
    RADIUS_MIN_KM,
    RADIUS_STEP_KM,
    SIDEBAR_WIDTH,
    STEP_DELAY_MS,
    UNCOLOURED,
    WINDOW_GEOMETRY,
    AppState,
    LatLon,
)


def build_ui(state: AppState, title: str) -> None:
    """Build the window: sidebar on the left, map on the right."""
    root = state["root"] = ctk.CTk()
    root.title(title)
    root.geometry(WINDOW_GEOMETRY)
    root.grid_columnconfigure(1, weight=1)
    root.grid_rowconfigure(0, weight=1)
    root.protocol("WM_DELETE_WINDOW", lambda: on_close(state))

    sidebar = ctk.CTkFrame(root, width=SIDEBAR_WIDTH, corner_radius=0)
    sidebar.grid(row=0, column=0, sticky="ns")
    sidebar.grid_propagate(False)  # keep SIDEBAR_WIDTH
    sidebar.grid_columnconfigure(0, weight=1)

    buttons = [
        ("▶ Play", on_play_pause),
        ("Reset", on_reset),
        ("Save channels…", on_save),
        ("Save towers…", on_save_towers),
        ("Find max radius", on_find_max_radius),
    ]
    for row, (text, handler) in enumerate(buttons):
        b = ctk.CTkButton(
            sidebar,
            text=text,
            corner_radius=CORNER_RADIUS,
            command=lambda h=handler: h(state),
        )
        b.grid(row=row, column=0, padx=PAD, pady=(PAD, 0), sticky="ew")
        if state["play_button"] is None:
            state["play_button"] = b  # first button is Play

    state["radius_label"] = ctk.CTkLabel(sidebar, text="")
    state["radius_label"].grid(
        row=10, column=0, padx=PAD, pady=(2 * PAD, 0), sticky="w"
    )
    steps = round((RADIUS_MAX_KM - RADIUS_MIN_KM) / RADIUS_STEP_KM)
    slider = state["radius_slider"] = ctk.CTkSlider(
        sidebar,
        from_=RADIUS_MIN_KM,
        to=RADIUS_MAX_KM,
        number_of_steps=steps,
        command=lambda v: set_radius(state, v),
    )
    slider.grid(row=11, column=0, padx=PAD, sticky="ew")
    slider.bind("<ButtonRelease-1>", lambda _e: rebuild(state))

    sidebar.grid_rowconfigure(30, weight=1)  # push status to the bottom
    state["status_label"] = ctk.CTkLabel(
        sidebar, text="", justify="left", anchor="w", wraplength=SIDEBAR_WIDTH - 2 * PAD
    )
    state["status_label"].grid(row=31, column=0, padx=PAD, pady=PAD, sticky="ew")

    state["map_widget"] = tkintermapview.TkinterMapView(root, corner_radius=0)
    state["map_widget"].grid(row=0, column=1, sticky="nsew")
    state["map_widget"].add_right_click_menu_command(
        "Add tower here",
        lambda coords: on_add_tower(state, coords),
        pass_coords=True,
    )
    state["map_widget"].add_right_click_menu_command(
        "Rename nearest tower",
        lambda coords: on_rename_tower(state, coords),
        pass_coords=True,
    )


def status(state: AppState, text: str) -> None:
    """Show a message at the bottom of the sidebar."""
    state["status_label"].configure(text=text)


def set_radius(state: AppState, value: float) -> None:
    """Store the radius (rounded to 0.1 km) and sync the label and slider."""
    state["radius_km"] = round(float(value), 1)
    state["radius_label"].configure(text=f"Link radius R = {state['radius_km']:.1f} km")
    state["radius_slider"].set(state["radius_km"])


def make_marker(state: AppState, v: int) -> Any:
    """Create the map marker of tower v, coloured by its current channel."""
    channel = state["current"].get(v)
    orig = state["old"][v]
    ch: Callable[[int | None], str] = lambda x: "?" if x is None else CHANNEL_NAMES[x]
    shown = orig if channel is None else channel
    label = f"{state['names'][v]} ({ch(orig)}→{'–' if channel is None else ch(channel)})"
    return state["map_widget"].set_marker(
        *state["pos"][v],
        text=label,
        marker_color_circle="white",
        marker_color_outside=(
            UNCOLOURED if shown is None else CHANNEL_VISUALS[shown][1]
        ),
        command=lambda _marker: on_remove_tower(state, v),
    )


def recolour(state: AppState, v: int) -> None:
    """Redraw marker v (marker colours are fixed at creation)."""
    state["markers"][v].delete()
    state["markers"][v] = make_marker(state, v)


def stop(state: AppState) -> None:
    """Cancel a pending animation tick."""
    if state["after_id"]:
        state["root"].after_cancel(state["after_id"])
    state["after_id"], state["playing"] = None, False
    if state["play_button"] is not None:
        state["play_button"].configure(text="▶ Play")


def rebuild(state: AppState) -> None:
    """Recompute the graph and colouring, then redraw circles, links and markers."""
    stop(state)
    pos = state["pos"]
    state["edges"] = build_edges(pos, state["radius_km"])
    state["steps"], state["final"], state["status"] = solve(
        len(pos), state["edges"], forbidden=state["old"]
    )
    state["step_idx"], state["current"] = 0, {}
    for item in state["markers"] + state["paths"] + state["circles"]:
        item.delete()
    m, r = state["map_widget"], state["radius_km"] / 2
    state["circles"] = [
        m.set_polygon(
            circle_points(p, r, CIRCLE_SEGMENTS),
            fill_color="",
            outline_color=CIRCLE_COLOUR,
            border_width=CIRCLE_WIDTH,
        )
        for p in pos
    ]
    state["paths"] = [
        m.set_path([pos[i], pos[j]], color=EDGE_COLOUR, width=EDGE_WIDTH)
        for i, j in state["edges"]
    ]
    state["markers"] = [make_marker(state, v) for v in range(len(pos))]
    hint(state)


def hint(state: AppState) -> None:
    """Summarise the graph and the solver result in the status line."""
    back = sum(kind == "unassign" for kind, _, _ in state["steps"])
    status(
        state,
        f"{len(state['pos'])} towers, {len(state['edges'])} links: {state['status']}."
        f"\n{len(state['steps'])} steps ({back} backtracks).",
    )


def advance(state: AppState) -> bool:
    """Apply the next delta; False (and a final message) when none is left."""
    if state["step_idx"] >= len(state["steps"]):
        status(state, f"Done: {state['status']} at R = {state['radius_km']} km.")
        return False
    kind, v, c = state["steps"][state["step_idx"]]
    if kind == "assign":
        state["current"][v] = c
    else:
        del state["current"][v]
    state["step_idx"] += 1
    recolour(state, v)
    status(
        state,
        f"Step {state['step_idx']}/{len(state['steps'])}: "
        f"{kind} {state['names'][v]} → {CHANNEL_VISUALS[c][0]}",
    )
    return True


def tick(state: AppState) -> None:
    """Advance one animation step and schedule the next tick if still playing."""
    state["after_id"] = None
    if not advance(state):
        stop(state)
    elif state["playing"]:
        state["after_id"] = state["root"].after(STEP_DELAY_MS, lambda: tick(state))


def on_play_pause(state: AppState) -> None:
    """Toggle animation playback (or replay from the start when finished)."""
    if state["playing"]:
        stop(state)
        return
    if state["step_idx"] >= len(state["steps"]):
        on_reset(state)
    state["playing"] = True
    state["play_button"].configure(text="⏸ Pause")
    tick(state)


def on_reset(state: AppState) -> None:
    """Reset the animation to the initial state."""
    stop(state)
    state["step_idx"], state["current"] = 0, {}
    for v in range(len(state["markers"])):
        recolour(state, v)
    hint(state)


def on_add_tower(state: AppState, coords: LatLon) -> None:
    """Add a new tower at coords and rebuild the graph."""
    state["next_id"] += 1
    state["names"].append(f"T{state['next_id']}")
    state["pos"].append(coords)
    state["old"].append(None)  # a new tower has no original channel
    rebuild(state)


def on_remove_tower(state: AppState, v: int) -> None:
    """Remove tower v and rebuild the graph."""
    del state["names"][v], state["pos"][v], state["old"][v]
    rebuild(state)


def on_rename_tower(state: AppState, coords: LatLon) -> None:
    """Rename the tower nearest to coords without rebuilding the graph."""
    if not state["pos"]:
        status(state, "No towers to rename.")
        return
    v = min(
        range(len(state["pos"])),
        key=lambda i: haversine_km(state["pos"][i], coords),
    )
    old_name = state["names"][v]
    new_name = (
        ctk.CTkInputDialog(
            title="Rename tower", text=f"New name for {old_name}:"
        ).get_input()
        or ""
    ).strip()
    if not new_name or new_name == old_name:
        return
    if new_name in state["names"]:
        status(state, f"Name “{new_name}” is already taken.")
        return
    state["names"][v] = new_name
    recolour(state, v)  # label only: graph and animation unchanged
    status(state, f"Renamed {old_name} → {new_name}.")


def on_save_towers(state: AppState) -> None:
    """Save current tower names, coordinates, and original channels to a CSV file."""
    path = filedialog.asksaveasfilename(
        defaultextension=".csv", filetypes=[("CSV", "*.csv")]
    )
    if path:
        Path(path).write_text(
            towers_csv(state["names"], state["pos"], state["old"]), encoding="utf-8"
        )
        status(state, f"Saved {len(state['names'])} towers to {Path(path).name}.")


def on_save(state: AppState) -> None:
    """Save the solved channel assignment to a JSON file."""
    if state["final"] is None:
        status(state, "Nothing to save: no 3-colouring at this radius.")
        return
    path = filedialog.asksaveasfilename(
        defaultextension=".json", filetypes=[("JSON", "*.json")]
    )
    if path:
        text = colouring_json(
            state["names"], state["final"], state["radius_km"], CHANNEL_NAMES
        )
        Path(path).write_text(text, encoding="utf-8")
        status(state, f"Saved to {Path(path).name}.")

def on_find_max_radius(state: AppState) -> None:
    """Set the largest colourable radius available on the slider."""
    _, r_fail, st = max_colorable_radius(state["pos"], state["old"])
    if st == "uncolourable":
        status(state, "No valid channel assignment, even at R = 0 km.")
        return
    if st == "step_limit":
        status(state, "Search limit reached. Maximum radius is unknown.")
        return

    min_tick = round(RADIUS_MIN_KM / RADIUS_STEP_KM)
    max_tick = round(RADIUS_MAX_KM / RADIUS_STEP_KM)
    for tick in range(max_tick, min_tick - 1, -1):
        r = round(tick * RADIUS_STEP_KM, 1)
        if r_fail is None or r < r_fail:
            set_radius(state, r)
            rebuild(state)
            status(state, f"Largest colourable slider radius: {r:.1f} km.")
            return

    status(state, "No colourable radius in the slider range.")


def poll_sigint(state: AppState) -> None:
    """Wake periodically so Ctrl+C (SIGINT) can close the Tk loop cleanly."""
    if state["sigint"]:
        on_close(state)
    else:
        state["root"].after(POLL_MS, lambda: poll_sigint(state))


def on_close(state: AppState) -> None:
    """Stop animation and destroy the main window."""
    stop(state)
    state["root"].destroy()


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(
        description="Animated 3-colouring (2.4 GHz channels 1, 6, 11) of towers on a map."
    )
    p.add_argument(
        "file",
        nargs="?",
        type=Path,
        default=Path(__file__).parent.parent / DEFAULT_FILE,
        help="CSV: name,lat,lon[,channel] (default: bundled Kyiv sample)",
    )
    p.add_argument(
        "-r",
        "--radius",
        type=float,
        default=DEFAULT_RADIUS_KM,
        help=f"link radius, km ({RADIUS_MIN_KM}-{RADIUS_MAX_KM}, default %(default)s)",
    )
    return p.parse_args()


def open_map(file: Path, radius_km: float) -> None:
    """Load towers, initialise AppState, build the UI, and start the event loop."""
    try:
        names, pos, old = load_towers(file)
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f"Cannot load {file}: {exc}") from exc

    state: AppState = {
        "names": names,
        "pos": pos,
        "old": old,
        "next_id": len(names),
        "markers": [],
        "paths": [],
        "circles": [],
        "steps": [],
        "step_idx": 0,
        "current": {},
        "playing": False,
        "after_id": None,
        "sigint": False,
        "edges": [],
        "final": None,
        "map_widget": None,
        "play_button": None,
        "radius_km": DEFAULT_RADIUS_KM,
        "radius_label": None,
        "radius_slider": None,
        "root": None,
        "status": None,
        "status_label": None,
    }
    build_ui(state, f"Tower 3-colouring — {file.name}")

    def update_sigint() -> None:
        state["sigint"] = True

    signal.signal(signal.SIGINT, lambda *_: update_sigint())
    set_radius(state, min(max(radius_km, RADIUS_MIN_KM), RADIUS_MAX_KM))
    if pos:  # an empty CSV starts on a blank map
        lats, lons = [p[0] for p in pos], [p[1] for p in pos]
        state["map_widget"].fit_bounding_box(
            (max(lats), min(lons)), (min(lats), max(lons))
        )
    rebuild(state)
    poll_sigint(state)
    state["root"].mainloop()


def main() -> None:
    args = parse_args()
    open_map(args.file, args.radius)


if __name__ == "__main__":
    main()
