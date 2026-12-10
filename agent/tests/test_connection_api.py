"""Rotas de conexão com um driver de teste.

O driver de teste existe só nos testes automatizados: ele permite verificar o fluxo
da API (sessão, troca de banco, limpeza) sem depender de um servidor Firebird.
A conexão real é coberta por ``test_firebird_integration.py``.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.firebird.client_library import ClientLibrary
from app.firebird.driver import ConnectionInfo, FirebirdError
from app.firebird.service import FirebirdService
from app.main import create_app
from tests.test_firebird_units import header_bytes


class _Conn:
    def __init__(self):
        self.closed = False
        self.info = ConnectionInfo("WI-V2.5.9", "11.2", 3, 8192, "WIN1252", None, 10, 2, True, True)

    def close(self):
        self.closed = True


class _Driver:
    name = "teste"

    def __init__(self, _lib):
        self.connections: list[_Conn] = []

    def connect(self, params):
        if params.password != "masterkey":
            raise FirebirdError("Usuário ou senha inválidos.")
        c = _Conn()
        self.connections.append(c)
        return c


@pytest.fixture
def fb(tmp_path):
    lib = ClientLibrary(tmp_path / "fbclient.dll", "x86", "x86", True, "ok")
    return FirebirdService(lib, driver_factory=_Driver)


@pytest.fixture
def api(settings, fb):
    with TestClient(create_app(settings, firebird=fb)) as c:
        code = c.app.state.pairing.current_code
        token = c.post("/api/pair", json={"code": code}).json()["token"]
        c.headers["Authorization"] = f"Bearer {token}"
        yield c


@pytest.fixture
def banco(tmp_path):
    path = tmp_path / "SYSPDV.FDB"
    path.write_bytes(header_bytes() + b"\0" * 8192)
    return path


def body(path, password="masterkey"):
    return {"database": str(path), "user": "SYSDBA", "password": password, "charset": "win1252"}


def test_inspecao_le_cabecalho(api, banco):
    r = api.post("/api/connection/inspect", json={"database": str(banco)})
    assert r.status_code == 200
    assert r.json()["header"]["firebird_version"] == "Firebird 2.5"


@pytest.mark.parametrize(
    ("database", "msg"),
    [("relativo.fdb", "caminho completo"), ("/nao/existe.fdb", "não encontrado")],
)
def test_caminho_invalido(api, database, msg):
    r = api.post("/api/connection/inspect", json={"database": database})
    assert r.status_code == 422
    assert msg in r.json()["detail"]


def test_extensao_invalida(api, tmp_path):
    f = tmp_path / "planilha.xlsx"
    f.write_bytes(b"x")
    assert api.post("/api/connection/inspect", json={"database": str(f)}).status_code == 422


def test_banco_firebird_3_recusado(api, tmp_path):
    f = tmp_path / "novo.fdb"
    f.write_bytes(header_bytes(ods_major=12, ods_minor=0))
    r = api.post("/api/connection/test", json=body(f))
    assert r.status_code == 422
    assert "Firebird 3.0" in r.json()["detail"]


def test_conectar_exige_sessao(api, banco):
    assert api.post("/api/connection", json=body(banco)).status_code == 409


def test_senha_errada(api, banco):
    api.post("/api/sessions")
    r = api.post("/api/connection", json=body(banco, password="errada"))
    assert r.status_code == 400
    assert r.json()["detail"] == "Usuário ou senha inválidos."


def test_ciclo_de_conexao(api, fb, banco):
    api.post("/api/sessions")
    r = api.post("/api/connection", json=body(banco))
    assert r.status_code == 200
    data = r.json()
    assert data["file_name"] == "SYSPDV.FDB"
    assert data["charset"] == "WIN1252"
    assert data["info"]["no_gc"] is True
    assert "password" not in r.text and "masterkey" not in r.text

    status = api.get("/api/connection").json()
    assert status["connection"]["file_name"] == "SYSPDV.FDB"
    assert api.get("/api/sessions/current").json()["session"]["stage"] == "explorador"

    # Trocar de banco fecha a conexão anterior.
    api.post("/api/connection", json=body(banco))
    first, second = fb.driver.connections
    assert first.closed and not second.closed

    assert api.delete("/api/connection").json() == {"disconnected": True}
    assert second.closed
    assert api.get("/api/connection").json()["connection"] is None


def test_nova_importacao_fecha_conexao(api, fb, banco):
    api.post("/api/sessions")
    api.post("/api/connection", json=body(banco))
    api.post("/api/sessions")
    assert fb.driver.connections[0].closed
    assert api.get("/api/connection").json()["connection"] is None


def test_verificacao_de_integridade(api, banco):
    api.post("/api/sessions")
    r = api.post("/api/connection/integrity", json={"database": str(banco)})
    assert r.status_code == 200
    session = api.app.state.sessions.current()
    check = session.extras["integrity"]
    check.wait(5)
    assert check.state.value == "inicial_pronto"

    api.post("/api/connection", json=body(banco))
    api.delete("/api/connection")
    check.wait(5)
    assert api.get("/api/connection").json()["integrity"]["state"] == "inalterado"


def test_integridade_detecta_alteracao(api, banco):
    api.post("/api/sessions")
    api.post("/api/connection/integrity", json={"database": str(banco)})
    check = api.app.state.sessions.current().extras["integrity"]
    check.wait(5)
    api.post("/api/connection", json=body(banco))
    with open(banco, "ab") as fh:
        fh.write(b"alterado")
    api.delete("/api/connection")
    check.wait(5)
    assert check.state.value == "alterado"


def test_status_informa_biblioteca_cliente(api):
    data = api.get("/api/status").json()
    assert data["capabilities"]["conexao"]["available"] is True
    assert data["firebird_client"]["arch"] == "x86"
