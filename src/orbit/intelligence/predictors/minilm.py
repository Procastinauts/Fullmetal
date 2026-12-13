"""MiniLM-specific text models. Never reuse the legacy 768-feature scaler."""
from pathlib import Path
import hashlib,json
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score,mean_absolute_error

ROOT=Path(__file__).resolve().parents[4]
MODEL_ID='sentence-transformers/all-MiniLM-L6-v2'
LABELS={0:'Meeting',1:'Reading',2:'Study',3:'Work'}
BUNDLE=ROOT/'data/models/minilm'
EMBEDDER=ROOT/'data/embedders/minilm'

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def embedder_fingerprint(path):
    files=sorted(p for p in Path(path).rglob('*') if p.is_file())
    return hashlib.sha256(''.join(str(p.relative_to(path))+digest(p) for p in files).encode()).hexdigest()

def load_embedder():
    from sentence_transformers import SentenceTransformer
    if not (EMBEDDER/'config.json').exists():
        raise ValueError('MiniLM is not installed. Run python setup_minilm.py first.')
    model=SentenceTransformer(str(EMBEDDER),local_files_only=True,trust_remote_code=False,device='cpu')
    if model.get_embedding_dimension()!=384: raise ValueError('MiniLM must produce 384 features')
    return model

def train(source=None):
    source=Path(source) if source else ROOT/'src/orbit/dataset_sample/chimera.csv'
    raw=pd.read_csv(source).dropna(subset=['Description','TaskType','Difficulty'])
    raw['Description']=raw.Description.astype(str).str.strip()
    raw['key']=raw.Description.str.lower().str.replace(r'\s+',' ',regex=True)
    raw=raw[raw.TaskType.isin(LABELS.values()) & raw.Difficulty.between(1,10) & raw.key.ne('')]
    # Repeated wording stays together; exclude conflicting category targets.
    conflicts=raw.groupby('key').TaskType.nunique()
    ambiguous=set(conflicts[conflicts>1].index)
    clean=raw[~raw.key.isin(ambiguous)].groupby('key',sort=True).agg(Description=('Description','first'),TaskType=('TaskType','first'),Difficulty=('Difficulty','median')).reset_index()
    if len(clean)<20 or clean.TaskType.value_counts().min()<2: raise ValueError('Not enough distinct descriptions to evaluate all categories')
    embedder=load_embedder()
    x=embedder.encode(clean.Description.tolist(),normalize_embeddings=False,show_progress_bar=True,convert_to_numpy=True)
    y=clean.TaskType.map({name:code for code,name in LABELS.items()}).to_numpy()
    difficulty=clean.Difficulty.to_numpy()
    tr,te=train_test_split(np.arange(len(clean)),test_size=0.2,random_state=42,stratify=y)
    category=make_pipeline(StandardScaler(),LogisticRegression(max_iter=3000,random_state=42))
    regressor=make_pipeline(StandardScaler(),Ridge(alpha=100))
    category.fit(x[tr],y[tr]);regressor.fit(x[tr],difficulty[tr])
    metrics={'category_accuracy':float(accuracy_score(y[te],category.predict(x[te]))),'difficulty_mae':float(mean_absolute_error(difficulty[te],np.clip(regressor.predict(x[te]),1,10))),'train_descriptions':len(tr),'test_descriptions':len(te)}
    # Evaluate before fitting deployment models on all retained descriptions.
    category.fit(x,y);regressor.fit(x,difficulty)
    BUNDLE.mkdir(parents=True,exist_ok=True)
    joblib.dump({'category':category,'difficulty':regressor},BUNDLE/'models.joblib')
    manifest={'embedding_model':MODEL_ID,'embedding_dimensions':384,'embedding_fingerprint':embedder_fingerprint(EMBEDDER),'preprocessing':'strip only; no prefix; normalize_embeddings=False','task_labels':LABELS,'sklearn_version':sklearn.__version__,'source_sha256':digest(source),'bundle_sha256':digest(BUNDLE/'models.joblib'),'unique_descriptions':len(clean),'excluded_ambiguous_descriptions':len(ambiguous),'evaluation':metrics,'note':'Single held-out description split; not evidence of real-world accuracy. Final models refit on all retained descriptions.'}
    (BUNDLE/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest

class MiniLMTextModels:
    def __init__(self):
        if not (BUNDLE/'manifest.json').exists(): raise ValueError('MiniLM models missing. Run python setup_minilm.py')
        self.manifest=json.loads((BUNDLE/'manifest.json').read_text())
        m=self.manifest
        if m['embedding_dimensions']!=384 or m['sklearn_version']!=sklearn.__version__ or m['task_labels']!={str(k):v for k,v in LABELS.items()}: raise ValueError('MiniLM model configuration mismatch; rebuild the model set')
        if digest(BUNDLE/'models.joblib')!=m['bundle_sha256'] or embedder_fingerprint(EMBEDDER)!=m['embedding_fingerprint']: raise ValueError('MiniLM artifacts changed; rebuild the matching model set')
        self.embedder=load_embedder();models=joblib.load(BUNDLE/'models.joblib')
        self.category=models['category'];self.difficulty=models['difficulty']
        if self.category.n_features_in_!=384 or self.difficulty.n_features_in_!=384: raise ValueError('Wrong model feature dimensions')
    def predict(self,description):
        text=description.strip()
        if not text: raise ValueError('Task description is empty')
        x=self.embedder.encode([text],normalize_embeddings=False,convert_to_numpy=True)
        code=int(self.category.predict(x)[0]);diff=float(self.difficulty.predict(x)[0])
        if code not in LABELS or not np.isfinite(diff): raise ValueError('Invalid model output')
        return LABELS[code],int(np.clip(np.rint(diff),1,10))
