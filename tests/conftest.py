import bootstrap
import numpy as np
import pandas as pd
import pytest
from sklearn.feature_extraction.text import HashingVectorizer
from intelligence.globs import trainer
from intelligence.service import Intelligence
from paths import SAMPLE_CSV

class FakeEmbedder:
    """Deterministic test double. Not used by the runnable application."""
    def encode(self, texts, **kwargs):
        if isinstance(texts, str): texts=[texts]
        return HashingVectorizer(n_features=64,alternate_sign=False).transform(texts).toarray()

@pytest.fixture
def intelligence(tmp_path, monkeypatch):
    monkeypatch.setattr(trainer, 'MODEL_STASH', tmp_path/'models')
    svc=Intelligence(embedder=FakeEmbedder())
    for index in ('task_type','difficulty','procrastination'):
        svc.approve(svc.recalibrate(index,SAMPLE_CSV))
    return svc
