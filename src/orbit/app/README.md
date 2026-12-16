# Orbit desktop

A native window around the existing Mark 3 UI. The HTML/CSS/JS files are **not modified**.

```
window (pywebview) ──► local server 127.0.0.1:<random port> ──► Planner (Mark 2) ──► Intelligence (Mark 1)
                          │  serves mark3/ + the /api/* that integration.js already calls
                          └─► SQLite file in your user data folder (tasks, calendar sessions, settings)
```

## Run

From the folder that contains `desktop/`, `intelligence/`, `optimizer/`, `shared/` and `mark3/`:

```sh
pip install -r requirements-desktop.txt
python -m desktop.app                         # native window
python -m desktop.app --browser               # your normal browser instead (use this if the window won't open, e.g. WSL)
python -m desktop.app --profile "Chronic Procrastinator"   # whose delay habits to plan for (default: Student)
```

Needs trained Mark 1 models in `intelligence/model_stash/` (see the notebook). Without them,
"Suggest schedule" shows a message saying the models are not trained.

## Where things live
- Tasks, sessions, settings: `orbit.sqlite3` in the per-user data folder
  (Windows `%LOCALAPPDATA%\Procrastinauts\Orbit`, macOS `~/Library/Application Support/Orbit`, Linux `~/.local/share/Orbit`).
- Calendar sessions are stored there too (the old version kept them in browser localStorage).
- "Export CSV" opens a native Save dialog.
- Existing browser data (localStorage from the website version) is not imported.

## Linux / WSL
pywebview needs a GUI backend: `pip install "pywebview[qt]"` (or GTK + WebKit2GTK from apt).
WSL needs WSLg (Windows 11). Otherwise run `--browser`, or run the app with Windows Python.

## Build an installer (untested; expect to iterate)
Build on each OS you ship to. Windows example:
```
pyinstaller --noconfirm --windowed --name Orbit desktop/app.py ^
  --add-data "mark3;mark3" --add-data "desktop/bridge.js;desktop" ^
  --add-data "intelligence/model_stash;intelligence/model_stash" ^
  --add-data "intelligence/local_model;intelligence/local_model"
```
(macOS/Linux use `:` instead of `;`.) torch makes the bundle large (1 GB+). When packaged, approved models
are kept in the user data folder because the bundle itself is read-only.

## Security
The server only listens on 127.0.0.1 and requires a secret cookie created at launch, a known Host header and a known
Origin, so other programs and websites cannot read or change your tasks through it.
