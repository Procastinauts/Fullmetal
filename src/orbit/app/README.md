# Orbit interface

The UI is now connected to the Python API and SQLite. Run `python main.py` from the repository root; do not use a static-only server.

See the [root setup guide](../../../README.md), [handoff](../../../INTEGRATION.md), and [executed validation](../../../VALIDATION.md).

`app.js` handles task entry, corrections, filters and summaries. `calendar.js` handles persisted sessions and actual start/finish entry. `integration.js` calls the backend for setup, settings, suggestions, scheduling, tracking, candidate training and explicit approval. `index.html` and `styles.css` preserve the existing responsive dashboard.

Task changes invalidate pending sessions for that task. Applying a schedule replaces selected owners' pending sessions, including manual ones; completed observations remain. Profiles are explicitly chosen. Model outputs are experimental. Completion likelihood is unavailable. There is no remote authentication or meeting-slot finder.
