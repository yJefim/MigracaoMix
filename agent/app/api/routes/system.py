"""Rotas de sistema: saúde, pareamento e capacidades."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from app.api.deps import bearer_token, get_pairing, require_auth
from app.core.config import APP_NAME, APP_VERSION
from app.core.security import PairingManager

router = APIRouter(prefix="/api", tags=["sistema"])

# Etapas do fluxo e a fase em que cada uma passa a funcionar.
CAPABILITIES = {
    "conexao": {"available": True, "phase": 2},
    "explorador": {"available": True, "phase": 3},
    "template": {"available": True, "phase": 4},
    "mapeamento": {"available": True, "phase": 5},
    "processamento": {"available": False, "phase": 6},
    "resultado": {"available": False, "phase": 6},
}


@router.get("/health")
def health() -> dict:
    """Verificação pública: só informa que o agente está no ar."""
    return {"status": "ok", "name": APP_NAME, "version": APP_VERSION}


class PairRequest(BaseModel):
    code: str = Field(min_length=4, max_length=32)


@router.post("/pair")
def pair(body: PairRequest, pairing: PairingManager = Depends(get_pairing)) -> dict:
    token = pairing.pair(body.code)
    if token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Código de pareamento inválido.")
    return {"token": token}


@router.post("/unpair")
def unpair(request_token: str = Depends(require_auth), pairing: PairingManager = Depends(get_pairing)) -> dict:
    pairing.revoke(request_token)
    return {"ok": True}


@router.get("/sistemas", dependencies=[Depends(require_auth)])
def sistemas() -> dict:
    """Sistemas de origem disponíveis (sem credenciais)."""
    from app.sistemas.modelo import carregar_sistemas  # noqa: PLC0415

    return {"sistemas": [s.public() for s in carregar_sistemas().values()]}


@router.get("/status", dependencies=[Depends(require_auth)])
def agent_status(request: Request) -> dict:
    return {
        "version": APP_VERSION,
        "capabilities": CAPABILITIES,
        "firebird_client": request.app.state.firebird.client.public(),
    }


__all__ = ["router", "bearer_token"]
