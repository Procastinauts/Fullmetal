"""Mark 1 public entry point.

    svc = Intelligence()
    guess = svc.suggest(task)                 # task type + difficulty guess -> show to the user
    est = svc.predict(task, guess)            # pass the user's corrections here if they changed it
    est.minutes

    report = svc.recalibrate("difficulty", "data.csv", "new_rows.csv")
    print(report)                             # compare with the live model
    svc.approve(report)                       # only if the user agrees
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import cached_property

import numpy as np
import pandas as pd

from globs.trainer import MODEL_STASH, Report, artifact_path, load_artifact, promote, search
from shared.schemas import Task

log = logging.getLogger(__name__)

EMBEDDER_NAME = "static-retrieval-mrl-en-v1"
LOCAL_MODEL = MODEL_STASH.parent / "local_model"


@dataclass(frozen=True)
class Attributes:
    task_type: int
    difficulty: float


@dataclass(frozen=True)
class Estimate:
    minutes: float
    attributes: Attributes


class Intelligence:
    def __init__(self):
        self._cache: dict[str, object] = {}

    # ---- loading (lazy, so importing this module is cheap) -------------------
    @cached_property
    def embedder(self):
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(EMBEDDER_NAME, cache_folder=str(LOCAL_MODEL))

    def _get(self, index: str):
        if index not in self._cache:
            model = load_artifact(artifact_path(index))
            if model is None:
                raise FileNotFoundError(
                    f"No trained '{index}' model in {MODEL_STASH}. "
                    f"Run recalibrate('{index}', <csv>) then approve() first.")
            self._cache[index] = model
        return self._cache[index]

    # ---- prediction ----------------------------------------------------------
    def suggest(self, task: Task) -> Attributes:
        """Step 1: guess type and difficulty from the description (the UI lets the user correct them)."""
        emb = self.embedder.encode([task.desc])                      # shape (1, dim)
        return Attributes(
            task_type=int(self._get("task_type").predict(emb)[0]),
            difficulty=float(self._get("difficulty").predict(emb)[0]),
        )

    def predict(self, task: Task, attrs: Attributes | None = None) -> Estimate:
        """Step 2: expected procrastination minutes, using confirmed/corrected attributes."""
        attrs = attrs or self.suggest(task)
        days_left = getattr(task, "days_to_deadline", None)
        row = pd.DataFrame([{
            "Profile": task.profile,
            "Day_Of_Week": task.start.isoweekday(),
            "Life_Event_Context": task.status,
            "Sleep_Hours": task.sleep,
            "TaskType": attrs.task_type,
            "Difficulty": attrs.difficulty,
            "Est_Duration_Mins": task.est_mins,
            "Days_To_Deadline": np.nan if days_left is None else days_left,
        }])
        model = self._get("procrastination")
        self._warn_unseen(model, row)
        return Estimate(float(model.predict(row)[0]), attrs)

    @staticmethod
    def _warn_unseen(model, row: pd.DataFrame) -> None:
        """OneHotEncoder(handle_unknown='ignore') zeroes unseen categories SILENTLY, which gives
        plausible-looking but wrong numbers (e.g. 'mon' vs 1). Make that loud."""
        try:
            enc = model.pipe.named_steps["columntransformer"].named_transformers_["cat"]
            for col, cats in zip(enc.feature_names_in_, enc.categories_):
                if row[col].iloc[0] not in set(cats.tolist()):
                    log.warning("%s=%r was never seen in training (known: %s)", col, row[col].iloc[0], cats.tolist())
        except (AttributeError, KeyError):
            pass

    # ---- recalibration (olddog) ----------------------------------------------
    def recalibrate(self, index: str, old_csv, new_csv=None) -> Report:
        """Train a candidate and score it against the live model. Nothing is replaced yet."""
        emb = None if index == "procrastination" else self.embedder
        return search(index, old_csv, new_csv, emb)

    def approve(self, report: Report) -> None:
        promote(report)
        self._cache.pop(report.index, None)   # next predict() loads the promoted model