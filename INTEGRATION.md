# Kabilan completion handoff

Start with the current [README](README.md), [validation evidence](VALIDATION.md), and `python main.py`.

## Original state observed

Based on `clifffinish` commit `f05e1fbc6ebd084756d12049d11ed21644940f57`.

- `python main.py` failed with `ModuleNotFoundError: src.orbit.mark1`.
- `python -m unittest discover -s tests -v` failed at the same import.
- The root app served a removed mark3 path; the optimizer service was a self-importing shim.
- Shared Task lacked type/difficulty/profile/context. Project construction still used the old positional schema.
- Trainer/service imported removed top-level modules; no sample CSV was bundled.
- Capacity ignored its computed sleep factor; reports matched project names instead of IDs.
- Calendar sessions remained browser-local; progress/tracking/recalibration had no working UI loop.

## Implementation

Public Mark 1 APIs, stable delay import path and the RidgeCV/optional-deadline-adjustment design are retained. The existing UI and greedy scheduling engine remain in place. Bootstrap/path configuration repairs the moved source layout. Task construction is explicit; `take_input` reuses Intelligence rather than fitting CSV data. A restored sample supports reproducible first setup; one embedder is used consistently in training and prediction. Bare legacy artifacts are refused.

The optimizer service now owns SQLite tasks, member settings, sessions, immutable completion observations and staged reports. Suggestions can be corrected before save. Planning yields a revision-bound preview; applying it persists pending sessions. Actual-work logging generates labelled observations and updates remaining work. Recalibration stages a candidate only; explicit approval promotes it with a backup, candidate hash and live-version checks.

Sleep affects capacity, urgency affects same-deadline ordering, reporting uses stable IDs, milestone rounding preserves total effort, and session overrun is distributed across a task's chunks. Dead input shims/duplicate predictors were removed after import checks. Dependency installation excludes sqlite and obsolete pins. Root startup serves the actual UI and exposes progress/retry for setup. Subsequent model loading is local-only.

## Decisions retained for the team

- Local-only demonstration, four fixed identities, explicit profile selection; not remote authentication.
- Start-delay proxy and elapsed-work measurement are explicit; genuine procrastination is not directly observed.
- Existing scheduler rules remain heuristic and predictions remain experimental.
- No automatic live replacement or automatic claim of improvement.
- No new completion classifier, member-assignment model or shared meeting optimizer beyond the requested completion loop.
