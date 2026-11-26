from sentence_transformers import SentenceTransformer
from nltk.corpus import stopwords 
from pathlib import Path
import re
import numpy as np 
import pickle
with open("./model_stash/tasktype.pkl", "rb") as file:
    task_model = pickle.load(file)
with open("./model_stash/difficulty.pkl", "rb") as file:
    diff_model = pickle.load(file)
with open("./model_stash/cat_scaler.pkl", "rb") as file:
    scaler = pickle.load(file)
embedder = SentenceTransformer(
    "nomic-ai/nomic-embed-text-v1",
    cache_folder="./local_model",
)

stop_words = set(stopwords.words('english'))
def preprocess(text: str) -> str:
    text  = text.lower()
    text  = re.sub(r'[^a-zA-Z\s]', '', text)
    words = [w for w in text.split() if w not in stop_words and len(w) > 1]
    return " ".join(words)

def grep(desc:str):
    desc_clean = preprocess(desc)
    emb = embedder.encode(desc_clean)
    emb_2d = np.array(emb).reshape(1, -1)
    emb_2d=scaler.transform(emb_2d)
    tasktype = task_model.predict(emb_2d)
    diff = diff_model.predict(emb_2d)
    return diff, tasktype
    
