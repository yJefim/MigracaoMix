"""Ponto de entrada: ``python -m app``.

Ao iniciar, o agente abre o navegador na própria interface já com o código de
pareamento no endereço (após ``#``, parte que o navegador não envia a servidores),
então o usuário não precisa digitar o código.
"""

from __future__ import annotations

import sys
import threading
import webbrowser

import uvicorn

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.main import create_app


def main() -> None:
    if "--escolher-arquivo" in sys.argv:  # usado pelo executável empacotado
        from app.tools.pick_file import main as pick  # noqa: PLC0415

        pick()
        return

    configure_logging()
    settings = get_settings()
    app = create_app(settings)
    url = f"http://{settings.host}:{settings.port}"
    print(f"  Agente Migração Mix em {url}", flush=True)

    has_ui = settings.frontend_dist and (settings.frontend_dist / "index.html").is_file()
    if settings.open_browser and has_ui:
        code = app.state.pairing.current_code
        threading.Timer(1.5, webbrowser.open, args=(f"{url}/#codigo={code}",)).start()

    uvicorn.run(app, host=settings.host, port=settings.port, log_config=None)


if __name__ == "__main__":
    main()
