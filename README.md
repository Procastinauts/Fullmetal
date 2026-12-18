# Orbit — Procastinots

Local-first student scheduling app: **task → review suggested attributes → plan → record actual work → train candidate → explicitly approve**.

This completion branch is based on `clifffinish` (`f05e1fb`). The scheduler and RidgeCV delay design are retained. Predictions are experimental; this is not a validated behavioural assessment or a guarantee of finishing on time.

## Quick start (Python 3.11–3.13)

Windows PowerShell, from the repository folder:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --setup --open-browser
```

macOS/Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py --setup --open-browser
```

Open **http://127.0.0.1:8767** if a browser does not open automatically. Stop with Ctrl+C. Starting `python main.py` without `--setup` also serves a first-run setup screen with progress and errors.

First setup downloads **sentence-transformers/static-retrieval-mrl-en-v1** and initializes any missing schema-2 models from the bundled demonstration CSV. Compatible bundled models are reused. Original incompatible artifacts are preserved in `model_stash/legacy/` rather than silently used. Expect a larger first dependency/model download, particularly PyTorch. A CPU is sufficient; no paid API key is required.

After successful setup, run offline:

```sh
python main.py --offline --open-browser
```

Use the virtual environment's Python as shown above. Offline mode does not download or train missing models. If setup fails, the UI/terminal shows the error; fix connectivity/dependencies and retry setup. A copied model must use this project's embedder and scikit-learn version. Only load trusted pickle artifacts.

## Demonstration walkthrough

1. Open **Member settings**. Choose a working profile for each owner you will schedule. This is an explicit user choice, not an inferred diagnosis.
2. Add a task. Enter context, sleep, urgency and an estimate. Click **Suggest type & difficulty**, correct either value if necessary, and save.
3. Open **Calendar → Suggest schedule**. Pick a future planning date and availability. Review predictions and any work that cannot fit.
4. **Replace pending sessions with this plan** persists the sessions in SQLite. It replaces selected members' pending/manual sessions; completed observations remain. A preview becomes invalid if records change.
5. Open a calendar session and click **Start work**, then **Finish & record outcome**. Optional actual timestamps let you enter a past observation. Finishing confirms that session's planned work was completed; remaining estimated work is reduced accordingly.
6. In **Models & tracking**, train a candidate. Compare its score with the live model, then approve explicitly if appropriate. Worse candidates require an additional explicit confirmation. Approval backs up the old model and reloads the new one; it does not retroactively change the calendar. Generate a fresh plan.

Tasks, sessions, profiles, tracking and pending reports persist in SQLite on this computer. Browser refreshes use the server records. The server binds to loopback only; this is **not an authenticated, remotely hosted multi-user service**. The four supplied member identities remain demo identities; add the other team members only after agreeing a membership/authentication design.

## Structure and stable contracts

- `main.py`: local HTTP server and first-run UI.
- `bootstrap.py`: central Python import bootstrap.
- `src/orbit/paths.py`: all file/model locations, relative to the repository rather than the working directory.
- `src/orbit/intelligence/service.py`: `suggest(desc)`, `fill(task, attrs=None)`, `delay_model`, `recalibrate(index, old_csv, new_csv=None)`, `approve(report)`.
- `src/orbit/intelligence/globs/trainer.py`: schema-2 candidates, scoring, explicit promotion and backups.
- `src/orbit/intelligence/predictors/delay.py`: RidgeCV delay model and optional project deadline-distance adjustment. Keep its **`intelligence.predictors.delay` import path stable** for pickle compatibility.
- `src/orbit/optimizer/service.py`: task storage, profiles, planning, actual-work logging and candidate review.
- `src/orbit/optimizer/predict.py`, `schedule.py`: session and project scheduling.
- `src/orbit/shared/schemas.py`: shared Task/Chunk contract; Task construction uses keywords.
- `src/orbit/app/`: existing UI, with corrections, setup, onboarding and tracking additions.
- `src/orbit/sample_data/chimera.csv`: restored bundled demonstration sample (930 rows). See its provenance note.

By default, observations live in `data/tasks.sqlite`, exported tracking in `data/tracking.csv`, the embedding in `data/embedding/`, and model artifacts in `intelligence/model_stash/`. `ORBIT_DATA_DIR` and `ORBIT_MODEL_DIR` override locations for isolated testing. Runtime observations, candidates and backups must not be committed. Live artifacts are pickled dictionaries `{schema: 2, sklearn: version, model: ...}`; the scikit-learn version is checked on loading.

## Modelling and scheduling decisions

- Text type: static embeddings + scaled logistic regression. Difficulty: the same embedding + scaled LassoCV. No silent fallback to TF-IDF or an incompatible old embedder.
- Delay: RidgeCV with categorical preprocessing; participant-held-out validation where possible. Category values are strings and weekdays are full names. Unseen categories warn once.
- **Urgency** affects ordering among tasks sharing a deadline; it is not silently added to the agreed regression feature set.
- **Sleep** affects expected delay and reduces effective daily capacity. Planning sleep/context explicitly override task context for that planning run.
- Planning-form availability overrides apply to all selected members; profiles are per member. The API uses saved member defaults when overrides are omitted. Recurring/free-busy calendar windows are not implemented.
- Large projects retain the original 25% estimate inflation, deadline buffer and 65% per-project/day policy. These are configurable heuristics, not learned truths. The scheduler is greedy, not a proof of global optimality.
- Existing task edits remove pending sessions for that task. Running sessions must be finished first. Completed observations are retained as historical snapshots.
- Actual start delay = max(0, actual start − planned start). This is an **observed proxy**, not proof of procrastination. Elapsed work includes pauses; there is no pause timer. `Actual_Duration_Mins` in exported training rows is elapsed work + start delay, preserving the model's overrun convention. `Active_Duration_Mins` is the observed elapsed work, despite the historical column name.
- Completion of a session credits its planned portion of work, not an assumption that spending more minutes automatically means more progress. The Finish action is the user's completion confirmation.

## Tests

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Automated tests use an explicit deterministic fake embedder, with the real regressors, persistence and scheduling code. They do not establish real embedding accuracy. The release was also exercised separately with the actual static embedding model and a browser; see `VALIDATION.md`.

## Remaining limits

Completion likelihood is not implemented. Task assignment is manual. There is no common meeting-slot finder, recurring availability, pause timer or automatic profile inference. Replanning is explicit rather than continuous. The bundled data has synthetic descriptions and uncertain behavioural provenance; predictive scores are weak. Candidate comparison is approximate because previous live training may overlap evaluation rows. Treat a higher score as review evidence, never proof of real-world improvement. Collect consented, consistently defined outcomes and validate on independent users/tasks before making effectiveness claims.

### Optional browser regression check

After first setup, install the optional browser tooling (not needed to run Orbit):

```sh
python -m pip install playwright
python -m playwright install chromium
python tests/browser_smoke.py --embedding data/embedding
```

This check copies the embedding into an isolated temporary directory, initializes fresh models through the setup UI, exercises the complete flow, then removes its test records. It never uses your actual task database. `--browser /path/to/chromium` can select an existing compatible executable. Original browser-only calendars are not automatically imported into the new SQLite calendar; old task records without attributes must be reviewed before scheduling.

## Double-click Windows edition

A portable edition is built by **Build Windows application** in GitHub Actions. A successful build publishes `Orbit-Windows.zip` under this repository's Releases. Extract the whole ZIP, then open **Orbit.exe**. Keep the small Orbit window running while you use the browser dashboard; close it to stop Orbit. There is no Python or VS Code installation and normal use is offline. Records are saved under your Windows Local AppData directory, separately from the downloaded app. See packaging/README.md for build details. Do not assume an executable is available until the Windows workflow has completed successfully.

## Native desktop edition (Tauri 2)

The native upgrade opens its own Windows window and uses private Rust/Python IPC, with no browser or localhost server. The **Build native Orbit desktop** workflow builds an NSIS setup executable, then installs, launches, reopens and uninstalls it before publishing. Download only a successful native release. The earlier portable/browser edition remains available separately.

See `UPGRADE.md` for architecture, preservation decisions and scope. The native interface adds teams/workspaces, dynamic members, availability, task boards, dependency scheduling, explanations, an isolated 4-team demo and team JSON backups. On-time probabilities and calibrated confidence remain unavailable rather than fabricated.
