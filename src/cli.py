"""Manage towers and assign channels from the terminal."""

import argparse
import csv
import math
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from logic import (
    build_edges,
    colouring_json,
    load_towers,
    max_colorable_radius,
    parse_channel,
    solve,
    towers_csv,
)
from states import CHANNEL_NAMES, DEFAULT_FILE, DEFAULT_RADIUS_KM


def radius_km(value: str) -> float:
    """Read a finite, non-negative link radius."""
    radius = float(value)
    if not math.isfinite(radius) or radius < 0:
        raise argparse.ArgumentTypeError("radius must be a finite number >= 0")
    return radius


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage towers and assign 2.4 GHz channels (1, 6, 11)."
    )
    input_options = argparse.ArgumentParser(add_help=False)
    input_options.add_argument(
        "-f",
        "--file",
        type=Path,
        default=Path(__file__).parent.parent / DEFAULT_FILE,
        help="input CSV (default: bundled Kyiv sample)",
    )
    output_options = argparse.ArgumentParser(add_help=False)
    output_options.add_argument(
        "-o", "--output", type=Path, help="write to a file (default: stdout)"
    )

    radius_options = argparse.ArgumentParser(add_help=False)
    radius_options.add_argument(
        "-r",
        "--radius",
        type=radius_km,
        default=DEFAULT_RADIUS_KM,
        help=f"link radius in km (default: {DEFAULT_RADIUS_KM})",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    file_options = [input_options, output_options]
    commands.add_parser("list", parents=file_options, help="list or export towers as CSV")
    commands.add_parser(
        "solve", parents=[*file_options, radius_options], help="assign channels as JSON"
    )
    commands.add_parser(
        "map", parents=[input_options, radius_options], help="open the interactive map"
    )
    commands.add_parser(
        "max-radius", parents=[input_options], help="find the feasible radius range"
    )
    add = commands.add_parser("add", parents=file_options, help="add a tower")
    add.add_argument("name")
    add.add_argument("lat", type=float)
    add.add_argument("lon", type=float)
    add.add_argument("--channel", choices=CHANNEL_NAMES, help="existing channel")
    remove = commands.add_parser(
        "remove", parents=file_options, help="remove a tower by name"
    )
    remove.add_argument("name")
    rename = commands.add_parser("rename", parents=file_options, help="rename a tower")
    rename.add_argument("name")
    rename.add_argument("new_name")
    return parser


def new_tower_name(value: str, names: list[str]) -> str:
    """Check that the new name is nonempty and unused."""
    name = value.strip()
    if not name:
        raise ValueError("tower name cannot be empty")
    if name in names:
        raise ValueError(f"tower name {name!r} is already taken")
    return name


def tower_index(names: list[str], value: str) -> int:
    """Find a tower by unique name."""
    name = value.strip()
    matches = [i for i, tower in enumerate(names) if tower == name]
    if not matches:
        raise ValueError(f"no tower named {name!r}")
    if len(matches) > 1:
        raise ValueError(f"more than one tower is named {name!r}")
    return matches[0]


def write_output(text: str, output: Path | None) -> None:
    """Write to stdout or replace the destination after writing the whole file."""
    if output is None:
        sys.stdout.write(text)
        return

    with NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=output.parent, delete_on_close=False
    ) as temp:
        temp.write(text)
        temp.close()
        Path(temp.name).replace(output)


def run(args: argparse.Namespace) -> int:
    if args.command == "map":
        from gui import open_map

        open_map(args.file, args.radius)
        return 0

    try:
        names, positions, old = load_towers(args.file)
    except (OSError, ValueError, KeyError, AttributeError, TypeError, csv.Error) as exc:
        raise ValueError(f"cannot read tower CSV {args.file}: {exc}") from exc

    if args.command == "solve":
        if len(names) != len(set(names)):
            raise ValueError("tower names must be unique for JSON export")
        if args.output is not None and (
            args.output.resolve() == args.file.resolve()
            or (args.output.exists() and args.output.samefile(args.file))
        ):
            raise ValueError("JSON output must be a different file from the input CSV")
        edges = build_edges(positions, args.radius)
        _, assignment, status = solve(len(positions), edges, record=False, forbidden=old)
        if assignment is None:
            message = (
                "Search limit reached. A valid assignment has not been ruled out."
                if status == "step_limit"
                else "No valid channel assignment at this radius."
            )
            print(message, file=sys.stderr)
            return 1
        write_output(
            colouring_json(names, assignment, args.radius, CHANNEL_NAMES) + "\n",
            args.output,
        )
        return 0

    if args.command == "max-radius":
        _, limit, status = max_colorable_radius(positions, forbidden=old)
        if status != "solved":
            message = (
                "Search limit reached. The maximum radius is unknown."
                if status == "step_limit"
                else "No valid channel assignment, even at R = 0 km."
            )
            print(message, file=sys.stderr)
            return 1
        if limit is None:
            print("A valid assignment exists for every non-negative link radius.")
        else:
            print(f"A valid assignment exists for 0 <= R < {limit} km.")
        return 0

    if args.command == "add":
        name = new_tower_name(args.name, names)
        if not (-90 <= args.lat <= 90 and -180 <= args.lon <= 180):
            raise ValueError(
                "latitude must be within [-90, 90] and longitude within [-180, 180]"
            )
        names.append(name)
        positions.append((args.lat, args.lon))
        old.append(parse_channel(args.channel))
    elif args.command == "remove":
        i = tower_index(names, args.name)
        del names[i], positions[i], old[i]
    elif args.command == "rename":
        i = tower_index(names, args.name)
        new_name = args.new_name.strip()
        if new_name != names[i]:
            names[i] = new_tower_name(new_name, names)

    write_output(towers_csv(names, positions, old), args.output)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = make_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
