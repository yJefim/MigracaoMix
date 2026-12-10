"""Ponto de entrada: ``python -m app``."""

from __future__ import annotations

import uvicorn

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.main import create_app


def main() -> None:
    configure_logging()
    settings = get_settings()
    print(f"  Agente Migração Mix em http://{settings.host}:{settings.port}", flush=True)
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, log_config=None)


if __name__ == "__main__":
    main()
