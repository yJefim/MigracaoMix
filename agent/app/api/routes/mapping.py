"""Rotas do mapeamento (Fase 5)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from app.api.deps import require_auth
from app.api.routes.connection import _handle as _handle_fb
from app.api.routes.connection import current_session, get_firebird
from app.excel.service import TemplateService, TemplateState
from app.firebird.service import ActiveConnection, FirebirdService
from app.mapping import servico
from app.mapping.modelo import Mapeamento, validar_estrutura
from app.mapping.sugestoes import sugerir_campos, sugerir_juncoes
from app.perfis.modelo import Variavel
from app.sessions.manager import Session, Stage

router = APIRouter(prefix="/api/mapping", tags=["mapeamento"], dependencies=[Depends(require_auth)])


def _templates(request: Request) -> TemplateService:
    return request.app.state.templates


def _salvos(request: Request) -> servico.MapeamentosSalvos:
    return servico.MapeamentosSalvos(request.app.state.settings.data_dir / "mapeamentos")


class Contexto:
    def __init__(self, session: Session, active: ActiveConnection | None, template: TemplateState | None) -> None:
        self.session = session
        self.active = active
        self.template = template

    @property
    def variaveis(self) -> list[Variavel]:
        return self.template.variables()[0] if self.template else []

    def exigir(self) -> tuple[ActiveConnection, list[Variavel]]:
        faltando = []
        if self.active is None:
            faltando.append("conecte um banco")
        if self.template is None:
            faltando.append("escolha o template")
        if faltando:
            raise HTTPException(status.HTTP_409_CONFLICT, "Antes de mapear: " + " e ".join(faltando) + ".")
        return self.active, self.variaveis  # type: ignore[return-value]


def contexto(
    session: Session = Depends(current_session),
    fb: FirebirdService = Depends(get_firebird),
    tpl: TemplateService = Depends(_templates),
) -> Contexto:
    return Contexto(session, fb.active(session), tpl.get(session))


def _invalido(fn, *args, **kwargs):
    try:
        return _handle_fb(fn, *args, **kwargs)
    except servico.MapeamentoInvalido as exc:
        raise HTTPException(422, {"mensagem": str(exc), "problemas": [p.model_dump() for p in exc.problemas]}) from None


def _estado(ctx: Contexto) -> dict:
    m = servico.obter(ctx.session)
    problemas = []
    if ctx.active and ctx.template:
        problemas = [p.model_dump() for p in validar_estrutura(ctx.active.get_schema(), m, ctx.variaveis)]
    return {
        "mapeamento": m.model_dump(mode="json"),
        "problemas": problemas,
        "pronto": bool(ctx.active and ctx.template),
        "banco": ctx.active.database.name if ctx.active else None,
        "template": ctx.template.stored.file_name if ctx.template else None,
    }


@router.get("")
def get_mapping(ctx: Contexto = Depends(contexto)) -> dict:
    return _estado(ctx)


@router.put("")
def put_mapping(body: Mapeamento, ctx: Contexto = Depends(contexto)) -> dict:
    """Guarda o mapeamento (mesmo incompleto) e devolve os problemas encontrados."""
    ctx.exigir()
    servico.guardar(ctx.session, body)
    ctx.session.stage = Stage.MAPEAMENTO
    return _estado(ctx)


@router.post("/sugestoes")
def sugestoes(ctx: Contexto = Depends(contexto)) -> dict:
    """Sugestões de relacionamentos e de campos. Nada é aplicado sem o usuário."""
    active, variaveis = ctx.exigir()
    schema = active.get_schema()
    m = servico.obter(ctx.session)
    if not m.tabela_principal:
        return {"juncoes": [], "campos": []}
    return {"juncoes": sugerir_juncoes(schema, m), "campos": sugerir_campos(schema, m, variaveis)}


@router.post("/validar")
def validar(ctx: Contexto = Depends(contexto)) -> dict:
    active, variaveis = ctx.exigir()
    return _invalido(servico.validar_completo, active.conn, active.get_schema(), servico.obter(ctx.session), variaveis)


@router.post("/previa")
def previa(limite: int = Query(20, ge=1, le=servico.MAX_PREVIA), ctx: Contexto = Depends(contexto)) -> dict:
    active, variaveis = ctx.exigir()
    return _invalido(servico.previa, active.conn, active.get_schema(), servico.obter(ctx.session), variaveis, limite)


@router.get("/valores")
def valores(tabela: str, coluna: str, ctx: Contexto = Depends(contexto)) -> dict:
    """Valores distintos de uma coluna, com quantidade (para conferir códigos e conversões)."""
    active, _ = ctx.exigir()
    return _invalido(servico.valores_distintos, active.conn, active.get_schema(), tabela, coluna)


@router.get("/csosn")
def csosn(ctx: Contexto = Depends(contexto)) -> dict:
    active, _ = ctx.exigir()
    return _invalido(servico.csosn_encontrados, active.conn, active.get_schema(), servico.obter(ctx.session))


# --------------------------------------------------------------------------- salvos
class SalvarBody(BaseModel):
    nome: str = Field(min_length=1, max_length=80)


@router.get("/salvos")
def listar_salvos(salvos: servico.MapeamentosSalvos = Depends(_salvos)) -> dict:
    return {"salvos": salvos.listar()}


@router.post("/salvos")
def salvar(body: SalvarBody, ctx: Contexto = Depends(contexto), salvos: servico.MapeamentosSalvos = Depends(_salvos)) -> dict:
    ctx.exigir()
    perfil = ctx.template.recognition() if ctx.template else None
    template = perfil.perfil_id if perfil else (ctx.template.stored.file_name if ctx.template else None)
    return salvos.salvar(body.nome, template, servico.obter(ctx.session))


@router.post("/salvos/{ident}/carregar")
def carregar(ident: str, ctx: Contexto = Depends(contexto), salvos: servico.MapeamentosSalvos = Depends(_salvos)) -> dict:
    ctx.exigir()
    try:
        m = salvos.carregar(ident)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mapeamento salvo não encontrado.") from None
    servico.guardar(ctx.session, m)
    return _estado(ctx)


@router.delete("/salvos/{ident}")
def excluir(ident: str, salvos: servico.MapeamentosSalvos = Depends(_salvos)) -> dict:
    try:
        salvos.excluir(ident)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mapeamento salvo não encontrado.") from None
    return {"excluido": True}
