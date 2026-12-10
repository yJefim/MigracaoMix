from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_health_publico(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_status_exige_pareamento(client):
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/status", headers={"Authorization": "Bearer invalido"}).status_code == 401


def test_pareamento_e_status(client, auth):
    r = client.get("/api/status", headers=auth)
    assert r.status_code == 200
    assert r.json()["capabilities"]["conexao"]["phase"] == 2


def test_codigo_aceita_hifen_e_minusculas(client):
    code = client.app.state.pairing.current_code
    formatted = f"{code[:4]}-{code[4:]}".lower()
    assert client.post("/api/pair", json={"code": formatted}).status_code == 200


def test_codigo_troca_apos_uso(client):
    code = client.app.state.pairing.current_code
    assert client.post("/api/pair", json={"code": code}).status_code == 200
    assert client.post("/api/pair", json={"code": code}).status_code == 401


def test_codigo_troca_apos_tentativas_erradas(client, settings):
    original = client.app.state.pairing.current_code
    for _ in range(settings.pairing_max_attempts):
        assert client.post("/api/pair", json={"code": "ERRADO00"}).status_code == 401
    assert client.app.state.pairing.current_code != original


def test_unpair_revoga_token(client, auth):
    assert client.post("/api/unpair", headers=auth).status_code == 200
    assert client.get("/api/status", headers=auth).status_code == 401


def test_origem_nao_autorizada_bloqueada(client):
    r = client.get("/api/health", headers={"Origin": "https://site-malicioso.example"})
    assert r.status_code == 403


def test_origem_autorizada_recebe_cors_e_pna(client):
    r = client.options(
        "/api/status",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
            "Access-Control-Request-Private-Network": "true",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert r.headers["access-control-allow-private-network"] == "true"


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.0.10", "exemplo.com"])
def test_agente_recusa_host_nao_local(host):
    with pytest.raises(ValidationError):
        Settings(host=host)


def test_ciclo_de_sessao(client, auth):
    assert client.get("/api/sessions/current", headers=auth).json()["session"] is None

    s1 = client.post("/api/sessions", headers=auth).json()
    dir1 = client.app.state.sessions.current().temp_dir
    assert dir1.is_dir()

    # Nova importação encerra e limpa a anterior.
    s2 = client.post("/api/sessions", headers=auth).json()
    assert s2["id"] != s1["id"]
    assert not dir1.exists()

    assert client.delete(f"/api/sessions/{s1['id']}", headers=auth).status_code == 404
    assert client.delete(f"/api/sessions/{s2['id']}", headers=auth).status_code == 200
    assert client.get("/api/sessions/current", headers=auth).json()["session"] is None
