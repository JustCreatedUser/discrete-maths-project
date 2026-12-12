"""Launch the terminal commands or the interactive tower map."""

import sys

from cli import main as cli_main


def main() -> int:
    args = sys.argv[1:]
    if (
        not args
        or args[0] in ("-r", "--radius")
        or args[0].startswith("--radius=")
        or args[0].lower().endswith(".csv")
    ):
        # Keep the original map shortcut: main.py [towers.csv] [-r RADIUS_KM].
        from gui import main as legacy_map

        legacy_map()
        return 0

    return cli_main(args)


if __name__ == "__main__":
    sys.exit(main())
