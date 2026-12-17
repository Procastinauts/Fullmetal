# Mark 1 — intelligence

Public API: `Intelligence.suggest(desc)`, `fill(task, attrs=None)`, `delay_model`, `recalibrate(index, old_csv, new_csv=None)`, `approve(report)`.

Use root `python main.py --setup` for first installation. Training and inference use the same static-retrieval-mrl-en-v1 model. Compatible schema-2 artifacts and the local embedding are loaded without downloading after setup. Legacy bare estimators are refused and preserved in model_stash/legacy. Candidates never replace a live model without explicit approval; the initial missing-model setup is separately requested by the user.

See the root README and VALIDATION.md. Preserve the `intelligence.predictors.delay` module path because trained pickles refer to it. No automatic completion classifier or automatic profile inference is claimed.
