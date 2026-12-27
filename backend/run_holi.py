"""Entry point for launching the Holi (होली) Windows x64 backend server."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure backend package root is importable (supports PyInstaller frozen builds too)
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn

from holi.api.main import app


def main() -> None:
    host = os.environ.get("HOLI_HOST", "127.0.0.1")
    port = int(os.environ.get("HOLI_PORT", "8765"))
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
