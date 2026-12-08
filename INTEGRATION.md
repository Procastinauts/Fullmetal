# Local integration handoff

Based on the GitHub ZIP for upstream dc11894a8ca53f6323f7160fab76ea72ba19e01f, downloaded 8 December 2026.

This is now a proper clone of Fullmetal on branch `preethi/connect-marks`, based on upstream dc11894. The earlier snapshot copy is separate. No changes to main are required.

## Run

Use Python 3.11–3.13 with requirements.txt installed in a virtual environment. From the repository root:

    python main.py --port 8767

On this machine, use `.venv/bin/python` in this checkout. Open http://127.0.0.1:8767 . The old UI remains separately at port 8765.

## Connected flow

Add task → SQLite → Calendar / Suggest schedule → Mark 1 text baseline → Mark 1 delay model → Mark 2 project/session scheduler → review → apply to calendar.

The app starts empty rather than importing demo records. Tasks persist in data/tasks.sqlite. Sessions are still browser-local. This is a local single-computer demo, with fixed demo member identities, not an authenticated multi-user deployment. Browser profiles do not share calendars. Existing UI data at port 8765 is unchanged.

## Changes

- Moved Mark 2's ProcrastinationModel to mark1/src/predictors/delay.py.
- Centralised Task and Chunk in shared/types.py.
- Added explicit task IDs throughout scheduling, avoiding ambiguity from duplicate descriptions.
- Added daily availability, future-date validation, task size limit (1440 minutes), owner isolation, API validation and SQLite persistence.
- Fixed scheduling fallback to respect start dates; capacity accounts for breaks.
- Tasks up to and including 240 minutes are loose tasks; longer tasks use the existing automatic milestone/project splitting. Project estimates are inflated by 25% as in the original algorithm.
- Replaced the broken interactive input path with the web form. Main entry point is root main.py.
- Calendar suggestions are previews; applying explicitly replaces selected members' existing sessions.

## Model limitations and decisions needing team review

The legacy embedding .pkl files are preserved but NOT executed by this integration. Their matching embedder/version and label mapping are not established. A separate TF-IDF + logistic/ridge text baseline is trained on unique descriptions from chimera.csv. It is explicitly labelled and has no established accuracy. The original Mark 2 delay model is trained on chimera.csv with participant-group validation; observed mean R² was about 0.055. This is weak predictive performance. No claim of optimality or reliable behaviour prediction is justified.

Completion likelihood remains unconnected. No automatic retraining or progress tracking is implemented. Milestones are generated automatically; custom milestone input is not in this UI. Scheduling defaults to the Student profile with one shared daily availability/sleep/context setting across selected members; there are no recurring meetings or individual availability windows. Saved task urgency/stress are not inputs to the Mark 2 delay model. Per-task sleep/context are retained but scheduling uses the explicitly entered planning context. Model outputs are estimates, not measurements.

Manual session edits do not rerun the optimizer. Updating a task does not automatically invalidate/recompute existing sessions. Review/replan after changing tasks. Calendar sessions are not synced to SQLite yet.

## Validation

    python -m unittest discover -s tests -v

Tests cover persistent storage, input validation, empty plans, overdue tasks, unavailable capacity, owner separation, future dates, deadlines and non-overlap using trained models. Browser check covered creating a task, generating a prediction/schedule preview, applying it, and deleting the test task. All test records were removed.

## Original model adapter

`python main.py --legacy-config /path/to/confirmed-config.json` selects the original saved category/difficulty models and connects their outputs to Mark 2. No silent baseline fallback occurs if setup fails.

Configuration requires `embedding_path` (a local, compatible SentenceTransformer), `sklearn_version` (the pickles record 1.9.1), and `task_labels` (confirmed mapping of numeric string keys 0–3 to Work/Study/Meeting/Reading). Original prototype category.py uses nomic-ai/nomic-embed-text-v1 and NLTK English stopword preprocessing; the Fullmetal installer currently selects all-MiniLM-L6-v2 instead. Saved scaler and text models expect 768 features. Dimensions alone do not prove compatibility. The mapping and original training embedder still require confirmation. Adapter implementation is present but original-model end-to-end execution is NOT verified.

The original delay pickle is preserved. Scheduling uses the moved Mark 2 delay model as requested in the handoff. Completion likelihood remains outside the current connected flow.
