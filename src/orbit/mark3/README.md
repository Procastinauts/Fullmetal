# Procrasti-NOT — team dashboard prototype

## Run from VS Code

In Terminal > New Terminal, run the following command. The explicit directory makes it work even if the terminal starts in your home folder:

```sh
python3 -m http.server 8766 --bind 127.0.0.1 --directory "/Users/Preethi/Documents/Codex/2026-10-21/ds/procrasti-not"
```

Open http://127.0.0.1:8766. If that server is already running, refresh the browser instead. Control+C stops the server.

## Features

Team dashboard with member workload and completion counts; task ownership; personal view for the demo profile Preethi; member and status filters; search; task details; add/edit/reassign/delete; CSV export. Task estimates are entered manually and workload sums exclude completed tasks. Dates may be in the past to represent overdue work. No automatic scheduling is implemented.

## Demo boundaries

Four example members and six example tasks are seeded once, explicitly labelled as demo records. They are not assertions about the real team's assignments or progress. Existing entries from the previous personal prototype are migrated to Preethi without deleting the original storage key. Storage is browser-local and origin-specific: ports 8765 and 8766 have separate saved records. This is not a hosted multi-user service; team members on separate devices cannot see each other's live changes. My tasks uses a fixed demo profile, not authentication. Predictions show Not available until real models are connected.

## Files

- index.html: structure, dashboard and task form.
- styles.css: responsive styling.
- app.js: local state, rendering, task operations, migration and export.

## Next integration

Connect a shared authenticated backend for members and tasks, then the Python prediction service once its input/output contract is agreed. A browser cannot directly execute the Python pickle. Never present sample records as measured results. The UI can show the full group while keeping a personal filtered view of the same task records.

## Verification

JavaScript syntax check passed. Browser checks covered member filtering, opening task details, status changes updating team totals and member workload, and personal-view filtering. Desktop and narrow-screen layouts inspected. Earlier personal entries remained present after migration.

## December input update

Task form now captures a description longer than 20 trimmed characters, exact due date with derived weekday, separate whole hours/minutes (stored as total minutes), life context (Project/Holiday/Normal), sleep hours (0–24 in half-hour steps), urgency (1–10), and stress (1–10). Existing tasks retain their saved information; newly required context is left blank until supplied. CSV export includes these fields. No new model or scheduling algorithm is connected. Logo is the supplied original JPEG. DAC and Local prototype labels removed; local-only/demo disclosure retained.

Validation: JavaScript syntax check passed and the updated dashboard was observed in the browser. Full form interaction verification was interrupted by loss of browser-tab access and remains outstanding.

## Weekly calendar
The Calendar view shows deadlines and manually planned work sessions. Use Plan session to choose a task, date, start time and duration. Click a session to edit or remove it. Switch between team and personal schedules. Session entry checks overlapping times for the same owner and dates after the deadline. Sessions are stored only in this browser; there is no automatic scheduler or shared backend yet.

## Interface structure
Overview shows the three earliest open deadlines and a compact team progress summary. Tasks contains the full list, member filters, search, sorting and CSV export. Calendar contains manual work sessions. Stress is optional and not used by the current model. Completion likelihood remains unavailable until integration is verified. Existing browser data is preserved.
