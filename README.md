# Project for Discrete Mathematics

## Contributors:
- Povar Roman
- Dyryl Daniel
- Serheieva Marta
- Ohlashennyi Vladyslav
- Kateryna Bondariuk

## Entry point

Run all commands through `src/main.py`. Use the `map` subcommand to open
the window, or `--help` to see the commands available in the terminal.

## Idea
Program, that let's you determine characteristics of cell towers on a map, so that
internet connection was stable. 

2.4GHz cell towers do not overlap their frequencies at channels 1, 6, 11, so putting them
close one with each other does not influence connection negatively.

If two towers' radiuses overlap, then they are considered connected and must not have the same channel.

## Mathematics involved
1. **Distance between towers:** haversine formula
2. **Depicting cell tower radius as a circle:** finding surrounding points to make a polygon on a map
3. **Choosing channel for each cell tower:** backtracking
4. **Finding the link radius at which a valid channel assignment becomes impossible**
5. **Connecting cell towers with overlapping radius**

## Primary inputs

### Coordinate in CSV:
```csv
name,lat,lon,channel
Бар,49.077937,27.680731,1
```

## Outputs
### Channel separation
JSON file like this:
```json
{"radius_km": 3.0, "towers": {"Bar": "1"}}
```
### Updated towers
In case user adds towers and wants to save them in the same format, as input .csv file.

## Dependencies management
**uv** - package manager
**customtkinter** - custom overlay for **tkinter** for better designs
**tkintermapview** - UI component for displaying actual maps
**argparse** - CLI management

## Quick start
1. `git clone https://github.com/JustCreatedUser/discrete-maths-project --depth 1`
2. Install dependencies: `uv sync`
3. Terminal commands: `uv run python src/main.py --help`
4. Open the map: `uv run python src/main.py map -f towers_kyiv.csv`

### Terminal examples

Every command accepts `-f FILE` to select a CSV. The bundled Kyiv sample is
the default. CSV and JSON output goes to the terminal unless you specify
`-o FILE`. Use the saved CSV as input to the next command.

```bash
uv run python src/main.py list
uv run python src/main.py solve --radius 3 -o channels.json
uv run python src/main.py max-radius
uv run python src/main.py map -f towers_kyiv.csv
uv run python src/main.py add "New tower" 50.45 30.53 --channel 6 -o edited.csv
uv run python src/main.py rename "New tower" "Kyiv East" -f edited.csv -o edited.csv
uv run python src/main.py remove "Kyiv East" -f edited.csv -o edited.csv
```

The `--channel` flag on `add` sets the tower's existing channel. The solver
assigns it a different one. `max-radius` reports the feasible range in
kilometres. Its upper bound is excluded because links appear at exactly
that distance.

## Project structure
### `src/main.py`
Single entry point for the command line and the map
### `src/cli.py`
Argument parsing and terminal commands for editing towers, assigning channels, and finding radius bounds
### `src/gui.py`
Map window, animation, and interactive controls
### `src/states.py`
File covering all constant variables and a global `AppState` type
### `src/logic.py`
Source of truth for all calculations

## Flow schematic
1.  **start map:** `main: dispatch map command -> gui: load towers -> build UI -> draw towers`
    
    **draw all towers:** `stop current animation -> create towers and their links -> distribute channels -> redraw circles/paths/markers -> display bottom hint`

2. **open file:**  `command-line argument only (see [1])`
3. **play/pause:** `make loop with timeouts per step -> advance (one tower)  ... done`
4. **reset:**      `stop animation -> reset states -> recolour all towers grey`
5. **save:**       `open popup to save a file -> create file and write it to output`
6. **close:**      `stop animations -> close the window -> exit`
7. **Ctrl+C:**     `set global state by quick function -> somewhere later check state -> close`
8. **radius:**     `slider drag -> when mouse released set global state and draw all towers`
9. **find max radius:** `find the first impossible radius -> choose the largest valid slider value -> redraw the map`
10. **edit towers in place:** `right-click map -> [add tower (push to global state, draw all towers), edit tower name (find closest tower to click, prompt for new name, rename tower and redraw it)]; click marker -> remove closest tower from state and redraw towers`
