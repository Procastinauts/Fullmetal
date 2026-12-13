"""Explicit first-run setup. Downloads encoder; inference then works offline."""
import argparse
import json
import shutil
from pathlib import Path
from sentence_transformers import SentenceTransformer
from orbit.intelligence.predictors.minilm import EMBEDDER, MODEL_ID, ROOT, train

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset', type=Path, help='Team chimera.csv; copied to the ignored local dataset folder')
    args = parser.parse_args()
    destination = ROOT / 'src/orbit/dataset_sample/chimera.csv'
    source = args.dataset or destination
    if not source.is_file():
        parser.error('Dataset missing. Ask the team for chimera.csv, then run python setup_minilm.py --dataset /path/to/chimera.csv')
    if source.resolve() != destination.resolve():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    if not (EMBEDDER / 'config.json').exists():
        model = SentenceTransformer(MODEL_ID, trust_remote_code=False, device='cpu')
        model.save(str(EMBEDDER))
    report = train(destination)
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
