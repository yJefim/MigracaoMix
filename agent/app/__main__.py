"""Ponto de entrada: ``python -m app`` ou ``MigracaoMix.exe``.

Ao iniciar, o agente abre o navegador na própria interface já com o código de
pareamento no endereço (após ``#``, parte que o navegador não envia a servidores),
então o usuário não precisa digitar o código.

Se o Migração Mix já estiver aberto neste computador, uma segunda execução só abre o
navegador na janela existente e encerra.
"""

from __future__ import annotations

import json
import socket
import sys
import threading
import urllib.request
import webbrowser

import uvicorn

from app.core.config import APP_NAME, APP_VERSION, EMPACOTADO, get_settings
from app.core.logging import configure_logging
from app.main import create_app


def _titulo_janela() -> None:
    if sys.platform == "win32":
        try:
            import ctypes  # noqa: PLC0415

            ctypes.windll.kernel32.SetConsoleTitleW(f"Migração Mix {APP_VERSION} — não feche esta janela")
        except Exception:  # noqa: BLE001
            pass


def _porta_em_uso(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def _ja_esta_aberto(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/health", timeout=2) as r:  # noqa: S310 — endereço local fixo
            return json.loads(r.read().decode()).get("name") == APP_NAME
    except Exception:  # noqa: BLE001
        return False


def _pausar_se_exe() -> None:
    if EMPACOTADO:
        try:
            input("\n  Pressione Enter para fechar esta janela.")
        except EOFError:
            pass


def main() -> None:
    if "--escolher-arquivo" in sys.argv:  # seletor de arquivo (processo separado)
        from app.tools.pick_file import main as pick  # noqa: PLC0415

        pick()
        return

    _titulo_janela()
    configure_logging()
    settings = get_settings()
    url = f"http://{settings.host}:{settings.port}"

    if _porta_em_uso(settings.host, settings.port):
        if _ja_esta_aberto(url):
            print("\n  O Migração Mix já está aberto neste computador.", flush=True)
            print(f"  Abrindo {url} no navegador. Use o código mostrado na outra janela.\n", flush=True)
            if settings.open_browser:
                webbrowser.open(url)
        else:
            print(f"\n  A porta {settings.port} já está sendo usada por outro programa.", flush=True)
            print("  Feche esse programa ou defina outra porta em MIGRACAO_PORT.", flush=True)
        _pausar_se_exe()
        return

    app = create_app(settings)
    print(f"\n  {APP_NAME} {APP_VERSION}", flush=True)
    print(f"  Interface em {url}", flush=True)
    print("  Deixe esta janela aberta enquanto usa o sistema. Para encerrar, feche-a.", flush=True)

    has_ui = settings.frontend_dist and (settings.frontend_dist / "index.html").is_file()
    if settings.open_browser and has_ui:
        code = app.state.pairing.current_code
        threading.Timer(1.5, webbrowser.open, args=(f"{url}/#codigo={code}",)).start()

    try:
        uvicorn.run(app, host=settings.host, port=settings.port, log_config=None)
    except Exception as exc:  # noqa: BLE001
        print(f"\n  Não foi possível iniciar o agente: {exc}", flush=True)
        _pausar_se_exe()


if __name__ == "__main__":
    main()
