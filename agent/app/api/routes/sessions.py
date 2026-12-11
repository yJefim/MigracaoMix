"""Rotas de sessão de importação."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel

from app.api.deps import get_sessions, require_auth
from app.sessions.manager import SessionManager
from app.sistemas.modelo import carregar_sistemas

router = APIRouter(prefix="/api/sessions", tags=["sessões"], dependencies=[Depends(require_auth)])


class NovaImportacao(BaseModel):
    sistema: str = "outros"


@router.post("", status_code=status.HTTP_201_CREATED)
def new_session(
    body: NovaImportacao | None = Body(default=None), sessions: SessionManager = Depends(get_sessions)
) -> dict:
    """Inicia uma nova importação a partir de um sistema de origem. Encerra e limpa a anterior."""
    ident = (body or NovaImportacao()).sistema
    sistema = carregar_sistemas().get(ident)
    if sistema is None:
        raise HTTPException(422, f"Sistema desconhecido: {ident}")
    if not sistema.disponivel:
        raise HTTPException(422, f"A migração do {sistema.nome} ainda está em desenvolvimento.")
    return sessions.start(sistema.id).public()


@router.get("/current")
def current_session(sessions: SessionManager = Depends(get_sessions)) -> dict:
    s = sessions.current()
    return {"session": s.public() if s else None}


@router.delete("/{session_id}")
def end_session(session_id: str, sessions: SessionManager = Depends(get_sessions)) -> dict:
    if not sessions.end(session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sessão não encontrada.")
    return {"ok": True}
