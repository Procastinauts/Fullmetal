"""Explicit first-run download and training. App inference runs offline afterward."""
import json
from sentence_transformers import SentenceTransformer
from mark1.src.predictors.minilm import EMBEDDER,MODEL_ID,train

def main():
    if not (EMBEDDER/'config.json').exists():
        model=SentenceTransformer(MODEL_ID,trust_remote_code=False,device='cpu')
        model.save(str(EMBEDDER))
    print(json.dumps(train(),indent=2))
if __name__=='__main__': main()
