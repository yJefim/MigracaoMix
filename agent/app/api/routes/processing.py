"""Rotas do processamento (Fase 6): verificar dados, gerar, acompanhar, baixar."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.api.deps import get_sessions, require_auth
from app.api.routes.mapping import Contexto, contexto
from app.extraction.processamento import Estado, Processamento
from app.mapping import servico
from app.sessions.manager import Session, SessionManager, Stage

router = APIRouter(prefix="/api/processing", tags=["processamento"], dependencies=[Depends(require_auth)])
EXTRA_JOB = "processamento"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class Iniciar(BaseModel):
    modo: Literal["analisar", "gerar"] = "analisar"
    pular_linhas_com_erro: bool = False


def _job(session: Session) -> Processamento | None:
    return session.extras.get(EXTRA_JOB)


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def iniciar(body: Iniciar, ctx: Contexto = Depends(contexto)) -> dict:
    active, variaveis = ctx.exigir()
    atual = _job(ctx.session)
    if atual and atual.ativo:
        raise HTTPException(status.HTTP_409_CONFLICT, "Já existe um processamento em andamento.")
    if atual and atual.arquivo:
        atual.arquivo.unlink(missing_ok=True)  # não acumula arquivos de gerações anteriores

    job = Processamento(modo=body.modo, pular_linhas_com_erro=body.pular_linhas_com_erro)
    ctx.session.extras[EXTRA_JOB] = job
    if not ctx.session.extras.get("_job_finalizer"):
        ctx.session.add_finalizer(lambda: (j := _job(ctx.session)) and j.cancelar())
        ctx.session.extras["_job_finalizer"] = True
    ctx.session.stage = Stage.PROCESSAMENTO
    job.iniciar(
        conn=active.conn,
        schema=active.get_schema(),
        mapeamento=servico.obter(ctx.session).model_copy(deep=True),
        variaveis=variaveis,
        template=ctx.template,
        pasta_saida=ctx.session.temp_dir / "saida",
        banco=active.database.name,
    )
    return job.public()


@router.get("")
def estado(sessions: SessionManager = Depends(get_sessions)) -> dict:
    s = sessions.current()
    job = _job(s) if s else None
    if s and job and job.estado == Estado.CONCLUIDO and job.modo == "gerar":
        s.stage = Stage.RESULTADO
    return {"processamento": job.public() if job else None}


@router.post("/cancelar")
def cancelar(sessions: SessionManager = Depends(get_sessions)) -> dict:
    s = sessions.current()
    job = _job(s) if s else None
    if not job or not job.ativo:
        raise HTTPException(status.HTTP_409_CONFLICT, "Nenhum processamento em andamento.")
    job.cancelar()
    return {"cancelando": True}


@router.get("/arquivo")
def baixar(sessions: SessionManager = Depends(get_sessions)) -> FileResponse:
    s = sessions.current()
    job = _job(s) if s else None
    if not job or job.modo != "gerar" or job.estado != Estado.CONCLUIDO or not job.arquivo or not job.arquivo.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nenhuma planilha gerada nesta importação.")
    return FileResponse(job.arquivo, media_type=XLSX, filename=job.arquivo.name)
