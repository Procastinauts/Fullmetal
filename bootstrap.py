"""Keep the historical intelligence.* import paths stable for saved models."""
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent / 'src' / 'orbit'
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))
