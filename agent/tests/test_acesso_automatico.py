"""Acesso sem código: a página servida pelo agente já traz o token."""

from __future__ import annotations

import re

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def cliente(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html><head><title>Migração Mix</title></head><body></body></html>", encoding="utf-8")
    settings = Settings(
        temp_root=tmp_path / "temp", data_dir=tmp_path / "dados", frontend_dist=dist, cleanup_interval_seconds=3600
    )
    with TestClient(create_app(settings), base_url="http://127.0.0.1:8765") as c:
        yield c


def _token(html: str) -> str | None:
    m = re.search(r'__MIX_TOKEN__="([^"]+)"', html)
    return m.group(1) if m else None


def test_pagina_local_traz_token_que_funciona(cliente):
    r = cliente.get("/")
    assert r.headers["cache-control"] == "no-store"
    token = _token(r.text)
    assert token
    sessao = cliente.post("/api/sessions", json={"sistema": "syspdv"}, headers={"Authorization": f"Bearer {token}"})
    assert sessao.status_code in (200, 201)


def test_rotas_da_interface_tambem_trazem_token(cliente):
    assert _token(cliente.get("/mapeamento").text)
    assert _token(cliente.get("/index.html").text)


def test_host_estranho_nao_recebe_token(cliente):
    r = cliente.get("/", headers={"host": "ataque.exemplo.com:8765"})
    assert r.status_code == 200
    assert _token(r.text) is None


def test_api_continua_exigindo_token(cliente):
    assert cliente.post("/api/sessions", json={"sistema": "syspdv"}).status_code == 401
