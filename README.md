# Project for Discrete Mathematics

## Contributors:
- Povar Roman
- Dyryl Daniel
- Serheieva Marta
- Ohlashennyi Vladyslav
- Kateryna Bondariuk

## Entry point - **src/main.py**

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
4. **Finding smallest cell tower radius to choose channels**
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
{"radius_km": 3.0, "towers": {"Bar": "1 channel"}}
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
3. Start: `uv run python src/main.py [towers.csv] [-r RADIUS_KM]`

## Project structure
### `src/main.py`
Entry point, covering all UI initialisation and binding all logic to visual interactions
### `src/states.py`
File covering all constant variables and a global `AppState` type
### `src/logic.py`
Source of truth for all calculations

## Flow schematic
1.  **start:** `main: parse arguments -> load towers -> build ui -> draw all towers -> poll_sigint`
    
    **draw all towers:** `stop current animation -> create towers and their links -> distribute channels -> redraw circles/paths/markers -> display bottom hint`

2. **open file:**  `command-line argument only (see [1])`
3. **play/pause:** `make loop with timeouts per step -> advance (one tower)  ... done`
4. **reset:**      `stop animation -> reset states -> recolour all towers grey`
5. **save:**       `open popup to save a file -> create file and write it to output`
6. **close:**      `stop animations -> close the window -> exit`
7. **Ctrl+C:**     `set global state by quick function -> somewhere later check state -> close`
8. **radius:**     `slider drag -> when mouse released set global state and draw all towers`
9. **find max radius:** `check all radius in a descending order -> set slider position -> draw all towers`
10. **edit towers in place:** `right-click map -> [add tower (push to global state, draw all towers), edit tower name (find closest tower to click, prompt for new name, rename tower and redraw it)]; click marker -> remove closest tower from state and redraw towers`
