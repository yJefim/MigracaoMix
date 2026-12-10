"""Rotas de conexão com o Firebird (Fase 2)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, SecretStr

from app.api.deps import get_sessions, require_auth
from app.firebird.driver import FirebirdError
from app.firebird.service import (
    ConnectionConflict,
    ConnectionInputError,
    FirebirdService,
    inspect_file,
    validate_database_path,
)
from app.sessions.manager import Session, SessionManager

router = APIRouter(prefix="/api/connection", tags=["conexão"], dependencies=[Depends(require_auth)])


def get_firebird(request: Request) -> FirebirdService:
    return request.app.state.firebird


def current_session(sessions: SessionManager = Depends(get_sessions)) -> Session:
    s = sessions.current()
    if s is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Inicie uma nova importação antes de conectar um banco.")
    s.touch()
    return s


def _handle(fn, *args, **kwargs):
    """Traduz erros do serviço em respostas HTTP."""
    try:
        return fn(*args, **kwargs)
    except ConnectionInputError as exc:
        raise HTTPException(422, str(exc)) from None
    except ConnectionConflict as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    except FirebirdError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from None


class PathBody(BaseModel):
    database: str = Field(max_length=1024)


class ConnectBody(PathBody):
    user: str = Field(default="SYSDBA", max_length=64)
    password: SecretStr = Field(max_length=128)
    charset: str | None = Field(default=None, max_length=32)
    host: str | None = Field(default=None, max_length=255)
    port: int | None = Field(default=None, ge=1, le=65535)

    def kwargs(self) -> dict:
        return {
            "database": self.database,
            "user": self.user.strip(),
            "password": self.password.get_secret_value(),
            "charset": self.charset,
            "host": self.host,
            "port": self.port,
        }


@router.get("/client")
def client_library(fb: FirebirdService = Depends(get_firebird)) -> dict:
    """Biblioteca cliente do Firebird encontrada e compatibilidade de arquitetura."""
    return fb.client.public()


@router.post("/pick-file")
def pick_file(fb: FirebirdService = Depends(get_firebird)) -> dict:
    """Abre o seletor de arquivos do sistema operacional neste computador."""
    return {"path": _handle(fb.pick_file)}


@router.post("/inspect")
def inspect(body: PathBody) -> dict:
    """Lê o cabeçalho do arquivo (versão, tamanho) sem abrir o banco."""
    return _handle(lambda: inspect_file(validate_database_path(body.database)))


@router.post("/test")
def test(body: ConnectBody, fb: FirebirdService = Depends(get_firebird)) -> dict:
    return {"ok": True, "info": _handle(fb.test, **body.kwargs())}


@router.post("")
def connect(body: ConnectBody, session: Session = Depends(current_session), fb: FirebirdService = Depends(get_firebird)) -> dict:
    return _handle(fb.connect, session, **body.kwargs())


@router.get("")
def connection_status(sessions: SessionManager = Depends(get_sessions), fb: FirebirdService = Depends(get_firebird)) -> dict:
    s = sessions.current()
    active = fb.active(s) if s else None
    return {
        "connection": active.public() if active else None,
        "integrity": fb.integrity(s) if s else None,
    }


@router.delete("")
def disconnect(session: Session = Depends(current_session), fb: FirebirdService = Depends(get_firebird)) -> dict:
    return {"disconnected": fb.disconnect(session)}


@router.post("/integrity")
def start_integrity(body: PathBody, session: Session = Depends(current_session), fb: FirebirdService = Depends(get_firebird)) -> dict:
    return _handle(fb.start_integrity, session, body.database)
