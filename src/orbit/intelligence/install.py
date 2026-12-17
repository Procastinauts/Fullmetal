"""Embedding installer. Prefer python main.py --setup for the complete first run."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
import bootstrap
from intelligence.service import Intelligence
if __name__=='__main__':Intelligence().install_embedding()
