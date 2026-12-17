"""Root package re-exports for clean layered imports (`services.*`)."""

from pathlib import Path
import sys

_BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))
