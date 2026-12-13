# Integration handoff

Branch: `preethi/connect-marks`. Includes main dc11894 and Clifford’s clifffinish f05e1fb restructuring. No main-branch changes.

## First run (MiniLM desktop prototype)

Use Python 3.11–3.13 in a virtual environment, from the repository root:

    python -m pip install -r requirements.txt
    python setup_minilm.py --dataset /path/to/chimera.csv
    python main.py --port 8767

Open http://127.0.0.1:8767 . On Preethi's machine use `.venv/bin/python`.

The team dataset is now ignored upstream. Obtain chimera.csv from the team; setup copies it to ignored src/orbit/dataset_sample/chimera.csv. It is required for delay-model training at startup.

Setup downloads all-MiniLM-L6-v2, trains its matching text models and writes a manifest. Model downloads and generated bundles live under ignored `data/`; they are not checked into Git. Startup subsequently loads the MiniLM bundle offline. If it is missing or incompatible, startup fails with instructions rather than silently using another model.

## Current structure

- `src/orbit/app`: browser UI and calendar.
- `src/orbit/intelligence`: text models, delay predictor, and Clifford’s public Intelligence API.
- `src/orbit/optimizer`: session and project scheduler.
- `src/orbit/shared/schemas.py`: common task and session types.
- Root `main.py` and `service.py`: local HTTP API, SQLite and orchestration.

The app injects the matching MiniLM bundle and fitted delay model into Intelligence. The scheduler calls the same delay model for candidate dates. Clifford’s candidate-model recalibration and promotion code is preserved but not part of the tested app flow; its separate stored artifacts are not automatically substituted for the MiniLM bundle. The README architecture diagram remains the proposed future structure.

## Connected flow

Task entry → SQLite → schedule preview → MiniLM task category/difficulty → moved Mark 2 delay model → Mark 2 session/project scheduling → review and apply calendar sessions.

Clifford confirmed on 8 December 2026: Meeting=0, Reading=1, Study=2, Work=3. MiniLM produces 384 features. Its classifier, difficulty regressor and separate scalers are trained together; none of the existing 768-feature artifacts is overwritten or reused for MiniLM. Category uses logistic regression (categorical target); difficulty uses ridge regression. Both have their own StandardScaler. Inference and training use the same stripped descriptions, without stopword removal or embedding normalisation. Manifest records the encoder fingerprint, dimensions, labels, sklearn version, source and model hashes.

## Evaluation

See reports/minilm-evaluation.json. Descriptions are grouped by normalised wording before splitting. Conflicting category labels exclude 63 distinct descriptions. Repeated difficulty labels are aggregated by median. Remaining 260 unique descriptions: 208 training, 52 held out, stratified by category, seed 42. Category accuracy: 0.75. Difficulty MAE: about 1.70 on the 1–10 scale. After evaluation, final models are fit on all 260 retained descriptions.

These are one-split dataset results, not proof of real-world accuracy. Dataset origin, label consistency and near-duplicate leakage require further review. Mark 2 delay-model participant-group CV R² is about 0.055; scheduling predictions remain experimental. No claim of optimality is justified.

## Later Nomic deployment

Original 768-feature pickle files remain unchanged under src/orbit/intelligence/model_stash. The opt-in adapter uses the original prototype's NLTK English stopword preprocessing and the confirmed label map. Install requirements-legacy.txt and the English stopword corpus, prepare a verified local Nomic encoder, copy config/nomic.example.json with its real absolute path, then:

    python main.py --legacy-config /path/to/nomic.json

The adapter verifies feature dimension and sklearn version. Nomic execution is not enabled or verified in this MiniLM milestone. A matching dimension alone is not proof that the encoder revision matches training. Validate encoder/preprocessing and predictions before the later switch. Baseline remains explicitly opt-in with `--text-model baseline` for comparison/testing only.

## Scheduling and storage

Tasks up to and including 240 minutes are loose tasks. Longer tasks use the original automatic project/milestone splitting and 25% estimate inflation. Inputs are limited to 1440 minutes. The scheduler respects start/deadline dates and capacity including breaks; unplaced work is reported. Stable task IDs survive splitting. Apply explicitly replaces selected members' browser sessions.

Tasks persist in data/tasks.sqlite. Sessions remain browser-local. No authentication or shared cross-device calendar, custom milestone UI, automatic progress tracking, or automatic recalculation after task edits. Planning uses the Student profile with shared daily availability/sleep/context across selected members. Task urgency/stress are retained but are not Mark 2 model inputs. Completion likelihood remains unavailable. Original demo UI at port 8765 is separate.

## Tests

    python -m unittest discover -s tests -v

Eight tests pass after MiniLM setup: persistence/validation, empty and overdue plans, capacity limits, owner isolation, deadlines/non-overlap, confirmed labels/bundle metadata, empty description rejection, and real MiniLM prediction through scheduling. MiniLM tests explicitly skip if setup has not been run. A run with skips is not full validation.

Browser verification on 13 December 2026: created a temporary task, generated a preview showing MiniLM category/difficulty and predicted delay, applied the proposed session to the weekly calendar, then removed the test task. The UI and API ran from the restructured source tree on port 8767.
