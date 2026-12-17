"""olddog: retrain -> score against the live model -> (approve) -> promote.

Nothing here overwrites a live model on its own. search() writes a *candidate*
next to the live file and returns a Report; promote(report) is the approval step.
"""
from __future__ import annotations

import pickle
import shutil
import warnings
import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LassoCV, LogisticRegression
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from intelligence.predictors.delay import ProcrastinationModel
from paths import MODEL_STASH, EMBEDDER_NAME

SCHEMA = 2   # bump when the artifact format changes; old files are refused, not misread


@dataclass(frozen=True)
class Spec:
    file: str
    kind: str        # "regression" | "classification"
    target: str      # CSV column
    make: object     # () -> estimator (wrapped as StandardScaler + estimator)


# Embedding-based models. Each is a FULL pipeline (scaler included), so there is no separate scaler file.
SPECS = {
    "task_type": Spec("tasktype.pkl", "classification", "TaskType",
                      lambda: LogisticRegression(max_iter=1000)),
    "difficulty": Spec("difficulty.pkl", "regression", "Difficulty",
                       lambda: LassoCV(cv=5, random_state=42, max_iter=10000)),
}
PROCRASTINATION_FILE = "procrastination.pkl"
# TODO: re-add "completion" / "bettercompletion" once their feature columns are defined.


def artifact_path(index: str) -> Path:
    if index == "procrastination":
        return MODEL_STASH / PROCRASTINATION_FILE
    if index not in SPECS:
        raise ValueError(f"Unknown model {index!r}; expected one of {['procrastination', *SPECS]}")
    return MODEL_STASH / SPECS[index].file


def save_artifact(model, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = {"schema": SCHEMA, "sklearn": sklearn.__version__, "model": model}
    temp = path.with_name(path.name + '.tmp')
    temp.write_bytes(pickle.dumps(blob, protocol=pickle.HIGHEST_PROTOCOL))
    temp.replace(path)


def load_artifact(path: Path):
    """Return the model, or None if the file doesn't exist yet."""
    path = Path(path)
    if not path.exists():
        return None
    blob = pickle.loads(path.read_bytes())
    if not (isinstance(blob, dict) and blob.get("schema") == SCHEMA):
        raise RuntimeError(f"{path.name} is a legacy artifact (bare model/scaler). "
                           "Rebuild it with recalibrate() + approve().")
    if blob["sklearn"] != sklearn.__version__:
        raise RuntimeError(f"{path.name} needs scikit-learn {blob['sklearn']}; "
                           f"running {sklearn.__version__}. Rebuild with this environment.")
    return blob["model"]


@dataclass
class Report:
    index: str
    metric: str
    new_score: float
    old_score: float | None
    mae: float | None
    n_rows: int
    candidate: Path
    digest: str = ""
    live_digest: str | None = None
    note: str = ""

    @property
    def better(self) -> bool:
        return self.old_score is None or self.new_score >= self.old_score

    def __str__(self) -> str:
        s = f"{self.index}: {self.metric} {self.new_score:.2f}"
        if self.mae is not None:
            s += f", MAE {self.mae:.2f}"
        s += f" on {self.n_rows} rows"
        if self.old_score is None:
            return s + " (no live model yet)"
        verdict = "higher score; review before approval" if self.better else "WORSE, keep the live model"
        return s + f" vs live {self.old_score:.2f} -> {verdict}"


def _load_csvs(old_csv, new_csv=None) -> pd.DataFrame:
    df = pd.read_csv(old_csv)
    if new_csv:
        df = pd.concat([df, pd.read_csv(new_csv)], ignore_index=True)
    return df


def _embed(df: pd.DataFrame, embedder) -> np.ndarray:
    return np.asarray(embedder.encode(df["Description"].tolist(), batch_size=64, show_progress_bar=True))


def _score(kind, model, X, y):
    pred = model.predict(X)
    if kind == "classification":
        return float(accuracy_score(y, pred)), None
    return float(r2_score(y, pred)), float(mean_absolute_error(y, pred))


def _stage(index, model, metric, new_score, old_score, mae, n_rows) -> Report:
    live = artifact_path(index)
    candidate = live.with_name(live.name + f".{uuid.uuid4().hex}.candidate")
    save_artifact(model, candidate)
    return Report(index, metric, new_score, old_score, mae, n_rows, candidate,
                  hashlib.sha256(candidate.read_bytes()).hexdigest(),
                  hashlib.sha256(live.read_bytes()).hexdigest() if live.exists() else None)


def search(index, old_df, new_df=None, embedding_model=None) -> Report:
    """Train a candidate for `index` from CSV path(s). Does NOT touch the live model."""
    if index == "procrastination":
        return _search_procrastination(old_df, new_df)
    if index not in SPECS:
        raise ValueError(f"Unknown model {index!r}; expected one of {['procrastination', *SPECS]}")
    if embedding_model is None:
        raise ValueError("embedding_model is required for embedding-based models")

    spec = SPECS[index]
    df = _load_csvs(old_df, new_df)
    df = df.drop_duplicates(subset=["Description"], keep="last").dropna(subset=["Description", spec.target])
    if len(df) < 15:
        raise ValueError('At least 15 distinct labelled descriptions are required')
    X, y = _embed(df, embedding_model), df[spec.target].to_numpy()
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42,
        stratify=y if spec.kind == 'classification' else None)

    # Score on held-out rows, and score the live model on the SAME rows.
    # (Caveat: the live model may have trained on some of them, which favours it slightly.)
    held_out = make_pipeline(StandardScaler(), spec.make()).fit(X_tr, y_tr)
    new_score, mae = _score(spec.kind, held_out, X_te, y_te)
    live = load_artifact(artifact_path(index))
    old_score = _score(spec.kind, live, X_te, y_te)[0] if live is not None else None

    final = make_pipeline(StandardScaler(), spec.make()).fit(X, y)   # ship the one trained on everything
    final.orbit_embedder = EMBEDDER_NAME
    metric = "accuracy" if spec.kind == "classification" else "R^2"
    return _stage(index, final, metric, new_score, old_score, mae, len(df))


def _search_procrastination(old_csv, new_csv) -> Report:
    """delay.py scores itself (cross-validated R^2). The live model's score comes from its own
    earlier training run, so the comparison is approximate rather than same-rows."""
    df = _load_csvs(old_csv, new_csv)
    model = ProcrastinationModel().fit(df)
    live = load_artifact(artifact_path("procrastination"))
    old_score = getattr(live, "cv_r2", None)
    return _stage("procrastination", model, "CV R^2", model.cv_r2, old_score, None, len(df))


def promote(report: Report) -> None:
    """Approval step: back up the live file, then swap the candidate in."""
    live = artifact_path(report.index)
    if report.candidate.parent.resolve() != live.parent.resolve():
        raise ValueError('Candidate is outside the approved model directory')
    if hashlib.sha256(report.candidate.read_bytes()).hexdigest() != report.digest:
        raise ValueError('Candidate changed; retrain and review again')
    current = hashlib.sha256(live.read_bytes()).hexdigest() if live.exists() else None
    if current != report.live_digest:
        raise ValueError('Live model changed after evaluation; stage a fresh candidate')
    load_artifact(report.candidate)  # validate before replacing live
    if live.exists():
        shutil.copy2(live, live.with_name(live.name + ".bak"))
    report.candidate.replace(live)
