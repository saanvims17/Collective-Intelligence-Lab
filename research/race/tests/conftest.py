from __future__ import annotations

import sys
from pathlib import Path

RACE_SRC = Path(__file__).resolve().parents[1] / "src"
if str(RACE_SRC) not in sys.path:
    sys.path.insert(0, str(RACE_SRC))
