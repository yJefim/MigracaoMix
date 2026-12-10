"""Dependências compartilhadas pelas rotas."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status

from app.core.security import PairingManager
from app.sessions.manager import SessionManager


def get_pairing(request: Request) -> PairingManager:
    return request.app.state.pairing


def get_sessions(request: Request) -> SessionManager:
    return request.app.state.sessions


def bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return token.strip()


def require_auth(request: Request, pairing: PairingManager = Depends(get_pairing)) -> str:
    """Exige um token de pareamento válido."""
    token = bearer_token(request)
    if not pairing.validate(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Interface não pareada com o agente.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token  # type: ignore[return-value]
