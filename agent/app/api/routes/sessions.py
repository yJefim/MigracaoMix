"""Rotas de sessão de importação."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_sessions, require_auth
from app.sessions.manager import SessionManager

router = APIRouter(prefix="/api/sessions", tags=["sessões"], dependencies=[Depends(require_auth)])


@router.post("", status_code=status.HTTP_201_CREATED)
def new_session(sessions: SessionManager = Depends(get_sessions)) -> dict:
    """Inicia uma nova importação. Encerra e limpa a anterior, se houver."""
    return sessions.start().public()


@router.get("/current")
def current_session(sessions: SessionManager = Depends(get_sessions)) -> dict:
    s = sessions.current()
    return {"session": s.public() if s else None}


@router.delete("/{session_id}")
def end_session(session_id: str, sessions: SessionManager = Depends(get_sessions)) -> dict:
    if not sessions.end(session_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Sessão não encontrada.")
    return {"ok": True}
