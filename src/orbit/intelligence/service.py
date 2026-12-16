"""Mark 1 public entry point.

    svc = Intelligence()

    # 1. task form saved -> guess what the optimizer needs, let the user correct it
    guess = svc.suggest(task.desc)             # Attributes(task_type="Work", difficulty=6)
    task = svc.fill(task, guess)               # Task with task_type + difficulty set

    # 2. scheduling -> hand the optimizer the delay model
    AutoScheduler(svc.delay_model, profile, today, ...)

    # 3. new tracking data -> retrain, compare, then (maybe) approve
    report = svc.recalibrate("procrastination", "history.csv", "new_rows.csv")
    print(report); svc.approve(report)
"""
from __future__ import annotations

import dataclasses
import logging
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from intelligence.globs.trainer import MODEL_STASH, Report, artifact_path, load_artifact, promote, search
from shared.schemas import Task

log = logging.getLogger(__name__)

EMBEDDER_NAME = "all-MiniLM-L6-v2"
LOCAL_MODEL = MODEL_STASH.parent / "local_model"
DIFFICULTY_RANGE = (1, 10)     # the optimizer divides difficulty by 10


@dataclass(frozen=True)
class Attributes:
    task_type: Any             # same type as the TaskType column in the training CSV (e.g. "Work")
    difficulty: int


class _DelayModel:
    """What the optimizer receives. Behaves exactly like ProcrastinationModel
    (.predict, .high_risk, .mean_sleep, .overrun, ...) but warns ONCE when it is fed a category
    value it never saw in training. OneHotEncoder(handle_unknown='ignore') would otherwise zero it
    silently and return plausible-looking, wrong numbers."""

    def __init__(self, model):
        self._m = model
        self._warned: set = set()

    def __getattr__(self, name):                       # only called for attributes not found here
        return getattr(self.__dict__["_m"], name)

    def predict(self, rows):
        self._check(rows)
        return self._m.predict(rows)

    def _check(self, rows) -> None:
        try:
            enc = self._m.pipe.named_steps["columntransformer"].named_transformers_["cat"]
        except (AttributeError, KeyError):
            return
        for col, cats in zip(enc.feature_names_in_, enc.categories_):
            for v in set(rows[col].tolist()) - set(cats.tolist()):
                if (col, v) not in self._warned:
                    self._warned.add((col, v))
                    log.warning("%s=%r was never seen in training (known: %s)", col, v, cats.tolist())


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

    # ---- task form -----------------------------------------------------------
    def suggest(self, desc: str) -> Attributes:
        """Guess task type + difficulty from the description (the UI lets the user correct it)."""
        emb = self.embedder.encode([desc])                          # shape (1, dim)
        kind = self._get("task_type").predict(emb)[0]
        diff = float(self._get("difficulty").predict(emb)[0])
        lo, hi = DIFFICULTY_RANGE
        return Attributes(
            task_type=kind.item() if hasattr(kind, "item") else kind,   # numpy str -> plain str
            difficulty=int(round(min(max(diff, lo), hi))),
        )

    def fill(self, task: Task, attrs: Attributes | None = None) -> Task:
        """Return a copy of `task` with task_type and difficulty set (guessed, or user-confirmed `attrs`)."""
        attrs = attrs or self.suggest(task.desc)
        return dataclasses.replace(task, task_type=attrs.task_type, difficulty=attrs.difficulty)

    # ---- scheduling ----------------------------------------------------------
    @property
    def delay_model(self) -> _DelayModel:
        """Pass this to AutoScheduler(model, ...)."""
        if "_delay" not in self._cache:
            self._cache["_delay"] = _DelayModel(self._get("procrastination"))
        return self._cache["_delay"]

    # ---- recalibration (olddog) ----------------------------------------------
    def recalibrate(self, index: str, old_csv, new_csv=None) -> Report:
        """Train a candidate and score it against the live model. Nothing is replaced yet."""
        emb = None if index == "procrastination" else self.embedder
        return search(index, old_csv, new_csv, emb)

    def approve(self, report: Report) -> None:
        promote(report)
        self._cache.clear()      # next call loads the promoted model (existing schedulers keep the old one)
