# Validation record — 17 December 2026

Completion branch based on `clifffinish` at `f05e1fbc6ebd084756d12049d11ed21644940f57`.

## Baseline actually run

- `python main.py`: failed before server start with `ModuleNotFoundError: src.orbit.mark1`.
- `python -m unittest discover -s tests -v`: collection/import failure at the same broken service import.

## Completed checks actually run

| Check | Result | Scope |
|---|---|---|
| `python -m pytest -q` | **17 passed** | Real model estimators with deterministic fake embeddings, SQLite, HTTP and scheduler |
| Python compilation | Passed | Root entry point, source and tests |
| `node --check` on app.js/calendar.js/integration.js | Passed | JavaScript syntax |
| `git diff --check` | Passed | Whitespace/patch integrity |
| Real static embedder first setup | Passed | Download, embeddings, all three models, schema-2 artifacts |
| CLI startup with local artifacts | Passed | `main.py --offline`, ready server |
| Offline loading/prediction with socket connections denied | Passed | Real bundled artifacts and locally saved embedding; zero network attempts |
| Browser walkthrough using actual models | Passed | Desktop Chromium; no JS page errors |
| Empty-model first-run setup through browser | Passed | Progress polling, real model training and ready transition using local embedding |
| Narrow-screen screenshot | Inspected | 390 × 844 viewport; horizontally scrollable week calendar |

The 17 pytest cases include train/approve/predict persistence, legacy refusal, candidate tampering and stale approvals, warn-once categories, fresh/legacy setup, retained corrections, single-task scheduling, project scheduling/report IDs and effort conservation, empty plans, save→schedule→persist, stale previews, start/finish→tracking→candidate→approval, invalid input/owner/capacity, overlap and started-session protection, and HTTP routing/static-file isolation.

The browser walkthrough exercised: explicit profile choice; actual static-embedding suggestion; user correction; task save; schedule preview; apply; reload persistence; manual session; actual start/finish; candidate creation; explicit approval; and narrow-screen layout. Its repeatable script is `tests/browser_smoke.py`, which isolates its DB/model files in a temporary directory. It is optional and requires Playwright plus Chromium. The execution environment's default Chromium download was blocked, so a compatible Chromium executable was supplied with `--browser`; this is test tooling, not an app dependency.

Pytest emitted one deprecation warning from the environment's preinstalled anyio pytest plugin; no application warning or failing test resulted. Windows portable packaging and a native Windows smoke test are tracked separately below; macOS installation was not run here. No remote authenticated multi-user deployment, field effectiveness trial, or completion-likelihood classifier was tested or claimed.

## Actual demonstration-model metrics

Using the agreed real static embedder and restored sample, with newest description labels retained:

| Model | Evaluation | Observed result |
|---|---|---:|
| Task type | Fixed stratified 80/20 split of 347 distinct descriptions | Accuracy **0.6714285714** |
| Difficulty | Fixed 80/20 split of 347 distinct descriptions | R² **0.1010974050**, MAE **1.9564377069** |
| Delay | Participant-group cross-validation, 930 rows | Mean R² **0.0386984052** |

Final text pipelines fit all 347 descriptions after their held-out scoring. The bundled delay model fits all 930 rows after CV. No test observation was included in bundled artifacts. These scores are weak and internal; sample provenance, synthetic descriptions and outcome-revealing wording limit interpretation. They do not show that real users procrastinate less or finish more tasks. Higher candidate scores do not guarantee improvement; the existing live/candidate comparison is approximate and may favour a live model that saw evaluation rows.

## Runtime measurement definitions

Observed start delay is max(0, actual start − planned start), not proof of avoidable procrastination. Logged elapsed work includes pauses. Exported Actual_Duration_Mins = elapsed work + start delay to match the model's overrun convention; Active_Duration_Mins stores elapsed work. Session completion credits the planned portion the user confirms as finished. Independent outcomes, consistent measurement and a real pilot are required before reliability claims.

## Expanded scenario checks

- 8,505 real delay-model predictions across profiles, weekdays, life contexts, task types, sleep, difficulty and duration: all finite, at least five minutes. This tests numerical stability, not predictive accuracy.
- 189 single-task scheduling scenarios: no checked overlap, deadline or capacity invariant failures; preview/apply/persistence succeeded. Durations included 1, 5, 30, 90, 240, 241 and 1,440 minutes.
- 24 deterministic mixed-workload scenarios, 576 tasks across four members: 1,270 placed sessions and 781 unplaced chunks; no checked owner, capacity, overlap, deadline or effort-conservation failures. Unplaced chunks are explicitly reported when the constrained schedule cannot fit them.
- A 241-minute project exposed a progress-rounding bug: completing its plan previously credited only 240.8 minutes. Fixed proportional credit using the rounded project total; regression cases cover 241, 333 and 599 minutes.
- Real embedding spot-check: eight of 15 illustrative descriptions matched the reviewer's intended task category. This tiny subjective sample is not a formal accuracy measurement. Keep user corrections and improve independently labelled examples.
- Repeated the real-model browser walkthrough successfully after the fix.

Repeat the optional matrices with `python tests/scenario_matrix.py` and `python tests/multitask_scenarios.py`. These scripts use temporary databases. The first also isolates candidate model files.

## Native Windows portable build

GitHub Actions run 49958244199 built the embedded CPython package on Windows. The native launcher smoke test passed: runtime imports, real embedding suggestion, profile setup, task save, schedule preview/apply and persisted sessions. The Windows package includes the runtime, dependencies and local embedding; data lives in Local AppData. Closing the launcher stops the local server. This is an unsigned student prototype; no installer, code-signing certificate or remote team synchronization is included.
