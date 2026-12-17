"""Mark 1 API: suggest, fill, delay_model, recalibrate, approve."""
from __future__ import annotations
import logging
from dataclasses import dataclass, replace
from functools import cached_property
import numpy as np
import pandas as pd
from intelligence.globs import trainer
from intelligence.globs.trainer import Report
from shared.schemas import Task
from paths import EMBEDDER_NAME, LOCAL_MODEL

log = logging.getLogger(__name__)

@dataclass(frozen=True)
class Attributes:
    task_type: str
    difficulty: float

@dataclass(frozen=True)
class Estimate:
    minutes: float
    attributes: Attributes

class _DelayView:
    def __init__(self, service): self.service = service
    def __getattr__(self, name): return getattr(self.service._get('procrastination'), name)
    def predict(self, rows):
        model = self.service._get('procrastination')
        self.service._warn_unseen(model, rows)
        return model.predict(rows)

class Intelligence:
    def __init__(self, embedder=None):
        self._cache = {}
        self._warned = set()
        if embedder is not None: self.__dict__['embedder'] = embedder

    @cached_property
    def embedder(self):
        from sentence_transformers import SentenceTransformer
        if (LOCAL_MODEL / 'modules.json').exists():
            return SentenceTransformer(str(LOCAL_MODEL), local_files_only=True)
        raise FileNotFoundError('Embedding is not installed. Run first-time setup while online.')

    def install_embedding(self, progress=print):
        if 'embedder' in self.__dict__: return
        from sentence_transformers import SentenceTransformer
        if not (LOCAL_MODEL / 'modules.json').exists():
            progress('Downloading static-retrieval-mrl-en-v1 (first setup only)…')
            model = SentenceTransformer(EMBEDDER_NAME)
            LOCAL_MODEL.mkdir(parents=True, exist_ok=True)
            model.save(str(LOCAL_MODEL))
            self.__dict__['embedder'] = model
        else:
            progress('Loading the local embedding model…')
            _ = self.embedder

    def _get(self, index):
        if index not in self._cache:
            model = trainer.load_artifact(trainer.artifact_path(index))
            if model is None: raise FileNotFoundError(f'No {index} model. Complete first-time setup.')
            if index != 'procrastination' and getattr(model, 'orbit_embedder', None) != EMBEDDER_NAME:
                raise RuntimeError('Text artifact uses another embedder; rebuild it before prediction')
            self._cache[index] = model
        return self._cache[index]

    def suggest(self, desc) -> Attributes:
        description = desc.desc if isinstance(desc, Task) else desc
        if not isinstance(description, str) or not description.strip(): raise ValueError('Description is required')
        emb = self.embedder.encode([description])
        typ = str(self._get('task_type').predict(emb)[0])
        diff = float(np.clip(self._get('difficulty').predict(emb)[0], 1, 10))
        return Attributes(typ, diff)

    def fill(self, task: Task, attrs=None) -> Task:
        attrs = attrs or (Attributes(task.task_type, task.difficulty) if task.task_type else self.suggest(task.desc))
        if not isinstance(attrs.task_type, str) or not attrs.task_type.strip(): raise ValueError('Task type must be text')
        if not np.isfinite(attrs.difficulty) or not 1 <= attrs.difficulty <= 10: raise ValueError('Difficulty must be 1–10')
        return replace(task, task_type=attrs.task_type, difficulty=float(attrs.difficulty))

    @property
    def delay_model(self):
        self._get('procrastination')
        return _DelayView(self)

    def predict(self, task, attrs=None):
        task = self.fill(task, attrs)
        from datetime import date
        start = task.start or date.today()
        row = pd.DataFrame([{'Profile': task.profile, 'Day_Of_Week': start.strftime('%A'),
            'Life_Event_Context': task.context, 'Sleep_Hours': task.sleep,
            'TaskType': task.task_type, 'Difficulty': task.difficulty,
            'Est_Duration_Mins': task.est_mins,
            'Days_To_Deadline': max(0, (task.deadline-start).days) if task.project else np.nan}])
        return Estimate(float(self.delay_model.predict(row)[0]), Attributes(task.task_type, task.difficulty))

    def _warn_unseen(self, model, rows):
        enc = model.pipe.named_steps['columntransformer'].named_transformers_['cat']
        for col, cats in zip(enc.feature_names_in_, enc.categories_):
            for value in rows[col].unique():
                key = (col, str(value))
                if value not in set(cats.tolist()) and key not in self._warned:
                    log.warning('%s=%r was never seen in training', col, value)
                    self._warned.add(key)

    def recalibrate(self, index, old_csv, new_csv=None) -> Report:
        emb = None if index == 'procrastination' else self.embedder
        return trainer.search(index, old_csv, new_csv, emb)

    def approve(self, report):
        trainer.promote(report)
        self._cache.pop(report.index, None)

    def ready(self):
        try:
            for index in ('task_type','difficulty','procrastination'): self._get(index)
            _ = self.embedder
            return True, ''
        except (RuntimeError, FileNotFoundError, ImportError) as error:
            return False, str(error)

    def setup(self, csv, progress=print):
        """Explicit first-run initialization. Never retrains an existing schema-2 model."""
        self.install_embedding(progress)
        for index in ('task_type','difficulty','procrastination'):
            path = trainer.artifact_path(index)
            try: existing = trainer.load_artifact(path)
            except RuntimeError:
                # Preserve original incompatible files; initialize a new schema-2 artifact.
                archive = path.parent / 'legacy'
                archive.mkdir(parents=True, exist_ok=True)
                target = archive / path.name
                if target.exists(): target = archive / (path.name + '.previous')
                path.replace(target)
                existing = None
            if existing is not None: continue
            progress(f'Training initial {index} model from bundled demonstration data…')
            report = self.recalibrate(index, csv)
            self.approve(report)  # initialization was explicitly requested, no live model exists
            progress(str(report))
        progress('Setup complete. Subsequent starts load local artifacts without downloading.')
