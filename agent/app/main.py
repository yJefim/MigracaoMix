"""Aplicação FastAPI do agente local."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from datetime import timedelta

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import connection as connection_routes
from app.api.routes import mapping as mapping_routes
from app.api.routes import processing as processing_routes
from app.api.routes import schema as schema_routes
from app.api.routes import template as template_routes
from app.api.routes import sessions as sessions_routes
from app.api.routes import system as system_routes
from app.core.config import APP_NAME, APP_VERSION, Settings, get_settings
from app.core.security import PairingManager
from app.excel.service import TemplateService
from app.firebird.service import FirebirdService
from app.sessions.manager import SessionManager

log = logging.getLogger(__name__)


def _print_code(code: str) -> None:
    # Vai direto ao console (não ao log) para que o usuário veja o código.
    print(f"\n  Código de pareamento da Migração Mix: {code[:4]}-{code[4:]}\n", flush=True)


async def _cleanup_loop(sessions: SessionManager, interval: int) -> None:
    while True:
        await asyncio.sleep(interval)
        try:
            sessions.expire_idle()
        except Exception:  # noqa: BLE001
            log.exception("Falha na limpeza automática de sessões")


def create_app(settings: Settings | None = None, firebird: FirebirdService | None = None) -> FastAPI:
    settings = settings or get_settings()

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        settings.temp_root.mkdir(parents=True, exist_ok=True)
        app.state.sessions.sweep_orphans()
        task = asyncio.create_task(_cleanup_loop(app.state.sessions, settings.cleanup_interval_seconds))
        try:
            yield
        finally:
            task.cancel()
            app.state.sessions.shutdown()

    app = FastAPI(title=APP_NAME, version=APP_VERSION, lifespan=lifespan)
    app.state.settings = settings
    app.state.pairing = PairingManager(
        max_attempts=settings.pairing_max_attempts,
        token_ttl=timedelta(hours=settings.token_ttl_hours),
        on_new_code=_print_code,
    )
    app.state.sessions = SessionManager(
        temp_root=settings.temp_root, ttl=timedelta(minutes=settings.session_ttl_minutes)
    )

    app.state.firebird = firebird or FirebirdService.from_settings(
        settings.firebird_client_library, settings.firebird_vendor_dir
    )

    app.state.templates = TemplateService()

    allowed = set(settings.allowed_origins)

    @app.middleware("http")
    async def origin_guard(request: Request, call_next):
        """Bloqueia chamadas de navegador vindas de origens não autorizadas."""
        origin = request.headers.get("origin")
        if origin and origin not in allowed and request.url.path.startswith("/api"):
            return JSONResponse({"detail": "Origem não autorizada."}, status_code=403)
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(allowed),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        # Página hospedada acessando endereço local (Private Network Access do Chrome).
        allow_private_network=True,
    )

    app.include_router(system_routes.router)
    app.include_router(sessions_routes.router)
    app.include_router(connection_routes.router)
    app.include_router(schema_routes.router)
    app.include_router(template_routes.router)
    app.include_router(mapping_routes.router)
    app.include_router(processing_routes.router)

    _mount_frontend(app, settings)
    return app


def _mount_frontend(app: FastAPI, settings: Settings) -> None:
    """Serve o build do frontend, se existir (modo principal de acesso)."""
    dist = settings.frontend_dist
    if not dist or not (dist / "index.html").is_file():
        return
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
    index = dist / "index.html"
    hosts_locais = {f"127.0.0.1:{settings.port}", f"localhost:{settings.port}"}

    def pagina(request: Request):
        """Entrega a interface já com acesso liberado (sem código de pareamento).

        Só quando o endereço é o do próprio agente (127.0.0.1/localhost): outro site
        não consegue ler esta página, e o Host impede truques de DNS apontando para cá.
        """
        if request.headers.get("host", "").lower() not in hosts_locais:
            return FileResponse(index)
        token = app.state.pairing.issue_token()
        html = index.read_text(encoding="utf-8").replace(
            "</head>", f'<script>window.__MIX_TOKEN__="{token}";</script></head>', 1
        )
        return HTMLResponse(html, headers={"Cache-Control": "no-store"})

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str, request: Request):
        if path.startswith("api"):
            return JSONResponse({"detail": "Não encontrado."}, status_code=404)
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and dist.resolve() in candidate.parents and candidate != index.resolve():
            return FileResponse(candidate)
        return pagina(request)
