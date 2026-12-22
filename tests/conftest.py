import os
from pathlib import Path

# Make tests independent of a local .env / Docker paths
ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("FP_CONFIG_DIR", str(ROOT / "config"))
os.environ.setdefault("FP_ENV", "dev")
