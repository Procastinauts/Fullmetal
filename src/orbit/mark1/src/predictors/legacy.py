"""Adapter for the team's original saved text models.
Requires a confirmed numeric task-label mapping; never guesses label meanings.
"""
from pathlib import Path
import json,pickle,re
import numpy as np

class LegacyTextModels:
    def __init__(self, config_path):
        import sklearn
        from sentence_transformers import SentenceTransformer
        from nltk.corpus import stopwords
        config=json.loads(Path(config_path).read_text())
        if sklearn.__version__ != config['sklearn_version']:
            raise ValueError('Use the scikit-learn version recorded in the model configuration')
        labels=config['task_labels']
        if set(labels)!=set(map(str,range(4))) or set(labels.values())!={'Work','Study','Meeting','Reading'}:
            raise ValueError('Supply the confirmed original task label mapping for codes 0–3')
        self.labels=labels
        self.stop_words=set(stopwords.words('english'))
        self.embedder=SentenceTransformer(config['embedding_path'],local_files_only=True,trust_remote_code=False)
        stash=Path(__file__).resolve().parents[1]/'model_stash'
        self.category=pickle.loads((stash/'tasktype.pkl').read_bytes())
        self.difficulty=pickle.loads((stash/'difficulty.pkl').read_bytes())
        self.scaler=pickle.loads((stash/'cat_scaler.pkl').read_bytes())
        if self.embedder.get_sentence_embedding_dimension()!=self.scaler.n_features_in_:
            raise ValueError('Embedder dimensions do not match the saved scaler')
    def predict(self, description):
        text=re.sub(r'[^a-zA-Z\s]','',description.lower())
        clean=' '.join(w for w in text.split() if w not in self.stop_words and len(w)>1)
        if not clean: raise ValueError('Task description has no usable words for the original model')
        x=self.scaler.transform(np.asarray(self.embedder.encode(clean)).reshape(1,-1))
        category=float(self.category.predict(x)[0]);difficulty=float(self.difficulty.predict(x)[0])
        if not np.isfinite(category) or not np.isfinite(difficulty): raise ValueError('Model returned a non-finite prediction')
        # Match the original prototype's integer conversion, with range checks.
        code=int(category)
        if str(code) not in self.labels: raise ValueError('Original model returned an unsupported task category')
        return self.labels[str(code)],int(np.clip(int(difficulty),1,10))
