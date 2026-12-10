"""Rotas do explorador do banco (Fase 3)."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.routes.connection import _handle, current_session, get_firebird
from app.firebird import query_builder as qb
from app.firebird.service import ActiveConnection, FirebirdService
from app.firebird.values import to_display
from app.sessions.manager import Session

router = APIRouter(prefix="/api/schema", tags=["explorador"])

EXTRA_SELECTION = "selected_tables"


def active_connection(
    session: Session = Depends(current_session), fb: FirebirdService = Depends(get_firebird)
) -> ActiveConnection:
    active = fb.active(session)
    if active is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Conecte um banco antes de explorar a estrutura.")
    return active


def _schema(active: ActiveConnection, refresh: bool = False):
    return _handle(active.get_schema, refresh)


def _relation_or_404(active: ActiveConnection, name: str):
    schema = _schema(active)
    if schema.get(name) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Tabela ou view não encontrada: {name}")
    return schema


@router.get("/relations")
def relations(refresh: bool = False, active: ActiveConnection = Depends(active_connection)) -> dict:
    schema = _schema(active, refresh)
    return {"relations": schema.summary(), "foreign_keys": len(schema.foreign_keys)}


@router.get("/relations/{name}")
def relation_detail(name: str, active: ActiveConnection = Depends(active_connection)) -> dict:
    return _relation_or_404(active, name).detail(name)


@router.get("/relations/{name}/sample")
def sample(
    name: str,
    limit: int = Query(50, ge=1, le=qb.MAX_SAMPLE_ROWS),
    active: ActiveConnection = Depends(active_connection),
) -> dict:
    """Primeiros registros, só para visualização (texto longo é truncado)."""
    schema = _relation_or_404(active, name)
    sql = qb.build_sample(schema, name, limit=limit)
    started = time.perf_counter()
    columns, rows = _handle(active.conn.select, sql)
    relation = schema.get(name)
    scales = [relation.column(c).scale if relation.column(c) else 0 for c in columns]
    return {
        "columns": columns,
        "rows": [[to_display(v, scale=sc) for v, sc in zip(row, scales)] for row in rows],
        "limit": limit,
        "elapsed_ms": round((time.perf_counter() - started) * 1000),
        "sql": sql,
    }


@router.get("/relations/{name}/count")
def count(name: str, active: ActiveConnection = Depends(active_connection)) -> dict:
    """Conta os registros. Em tabelas grandes pode demorar: a interface pede confirmação."""
    schema = _relation_or_404(active, name)
    started = time.perf_counter()
    _, rows = _handle(active.conn.select, qb.build_count(schema, name))
    return {"count": int(rows[0][0]), "elapsed_ms": round((time.perf_counter() - started) * 1000)}


@router.get("/relationships")
def relationships(active: ActiveConnection = Depends(active_connection)) -> dict:
    """Chaves estrangeiras declaradas no banco (base para o mapeamento da Fase 5)."""
    return {"foreign_keys": _schema(active).relationships()}


class Selection(BaseModel):
    tables: list[str] = Field(default_factory=list, max_length=200)


@router.get("/selection")
def get_selection(session: Session = Depends(current_session)) -> dict:
    return {"tables": session.extras.get(EXTRA_SELECTION, [])}


@router.put("/selection")
def set_selection(
    body: Selection,
    session: Session = Depends(current_session),
    active: ActiveConnection = Depends(active_connection),
) -> dict:
    """Tabelas escolhidas para compor a consulta (usadas no mapeamento)."""
    schema = _schema(active)
    unknown = [t for t in body.tables if schema.get(t) is None]
    if unknown:
        raise HTTPException(422, f"Tabela(s) não encontrada(s): {', '.join(unknown)}")
    tables = list(dict.fromkeys(body.tables))  # sem duplicados, na ordem escolhida
    session.extras[EXTRA_SELECTION] = tables
    return {"tables": tables}
