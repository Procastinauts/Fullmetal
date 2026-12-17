"""All runtime paths and model identity live here; launch from any directory."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(__file__).resolve().parent
UI = SOURCE / 'app'
DATA = Path(os.environ.get('ORBIT_DATA_DIR', ROOT / 'data')).resolve()
MODEL_STASH = Path(os.environ.get('ORBIT_MODEL_DIR', SOURCE / 'intelligence' / 'model_stash')).resolve()
LOCAL_MODEL = Path(os.environ.get('ORBIT_EMBEDDING_DIR', DATA / 'embedding')).resolve()
SAMPLE_CSV = SOURCE / 'sample_data' / 'chimera.csv'
EMBEDDER_NAME = 'sentence-transformers/static-retrieval-mrl-en-v1'
