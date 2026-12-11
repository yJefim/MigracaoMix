"""Rotas do template Excel (Fase 4)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, Field

from app.api.deps import require_auth
from app.api.routes.connection import current_session
from app.excel.biblioteca import carregar_biblioteca
from app.excel.service import TemplateService
from app.excel.storage import TemplateFileError
from app.perfis.modelo import carregar_perfis
from app.sessions.manager import Session

router = APIRouter(prefix="/api/template", tags=["template"], dependencies=[Depends(require_auth)])


def get_templates(request: Request) -> TemplateService:
    return request.app.state.templates


def _handle(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except TemplateFileError as exc:
        raise HTTPException(422, str(exc)) from None


@router.post("")
def upload(
    file: UploadFile = File(...),
    session: Session = Depends(current_session),
    svc: TemplateService = Depends(get_templates),
) -> dict:
    """Recebe o template. O original é guardado somente leitura e nunca é alterado."""
    return _handle(svc.upload, session, file.file, file.filename or "").public()


@router.get("/library")
def library() -> dict:
    """Templates guardados no agente, prontos para escolher."""
    perfis = carregar_perfis()
    return {
        "templates": [
            {
                "id": m.id,
                "nome": m.nome,
                "descricao": m.descricao,
                "perfil": m.id in perfis,
                "variaveis": len(perfis[m.id].variaveis) if m.id in perfis else None,
                "disponivel": m.integro(),
            }
            for m in carregar_biblioteca().values()
        ]
    }


@router.post("/library/{model_id}")
def use_library(
    model_id: str, session: Session = Depends(current_session), svc: TemplateService = Depends(get_templates)
) -> dict:
    """Carrega um template da biblioteca na importação atual."""
    return _handle(svc.from_library, session, model_id).public()


@router.get("")
def current(session: Session = Depends(current_session), svc: TemplateService = Depends(get_templates)) -> dict:
    state = svc.get(session)
    return {"template": state.public() if state else None}


class SheetChoice(BaseModel):
    sheet: str = Field(max_length=31)
    header_row: int | None = Field(default=None, ge=1, le=1000)
    data_start_row: int | None = Field(default=None, ge=2, le=1_048_576)


@router.put("/sheet")
def choose_sheet(
    body: SheetChoice, session: Session = Depends(current_session), svc: TemplateService = Depends(get_templates)
) -> dict:
    """Escolhe a aba e, se preciso, corrige a linha de cabeçalho e de início dos dados."""
    return _handle(svc.select_sheet, session, body.sheet, body.header_row, body.data_start_row).public()


@router.delete("")
def remove(session: Session = Depends(current_session), svc: TemplateService = Depends(get_templates)) -> dict:
    if not svc.remove(session):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nenhum template carregado.")
    return {"removed": True}


@router.get("/profiles")
def profiles() -> dict:
    """Perfis de template cadastrados (variáveis conhecidas)."""
    return {
        "profiles": [
            {"id": p.id, "nome": p.nome, "aba": p.aba, "variaveis": len(p.variaveis), "versao": p.versao}
            for p in carregar_perfis().values()
        ]
    }
