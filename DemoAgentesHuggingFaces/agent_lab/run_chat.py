#!/usr/bin/env python3
"""Sobe o sidecar de chat (visualização simulada + contrato /v1/chat).

    CHAT_SIMULATED_RENDER=0  → sem passos/digitação (modo anexável)
    CHAT_SIMULATED_UI=0      → não serve o HTML
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    try:
        import uvicorn
    except ImportError:
        print("Instale o sidecar: pip install fastapi uvicorn", file=sys.stderr)
        return 1
    host = os.getenv("CHAT_HOST", "127.0.0.1")
    port = int(os.getenv("CHAT_PORT", "8765"))
    print(f"Chat OrientAI em http://{host}:{port}", flush=True)
    uvicorn.run("app.api:app", host=host, port=port, reload=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
