"""Where the app keeps its data. WR_DATA_DIR overrides; default is ../../var next to the backend.

Layout: cache/ (raw crawled pages), data/ (parsed JSON), icons/, videos/, splash/, app.db
"""
import os
from pathlib import Path

ROOT = Path(os.environ.get("WR_DATA_DIR") or Path(__file__).resolve().parents[2] / "var").resolve()
# Seed files (hand-made / translated content). WR_SEED_DIR overrides: in the Docker image the seed is not
# baked in (part of it comes from sites that only allow personal use), it is copied to <data>/seed instead.
SEED = Path(os.environ.get("WR_SEED_DIR") or Path(__file__).resolve().parents[2] / "seed").resolve()
DB = ROOT / "app.db"
