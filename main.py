"""Root ASGI entrypoint allowing `uvicorn main:app --reload` from the project root."""

from pathlib import Path
import sys

_BACKEND_DIR = Path(__file__).resolve().parent / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.main import app, create_app  # noqa: E402, F401
