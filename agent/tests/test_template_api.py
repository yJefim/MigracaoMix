from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from app.excel.storage import sha256_file

FIX = Path(__file__).parent / "fixtures" / "templates"
MERC = FIX / "TEMPLATE_MERCADORIAS.xlsx"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def api(client, auth):
    client.headers.update(auth)
    client.post("/api/sessions")
    return client


def enviar(api, path: Path, nome: str | None = None):
    with open(path, "rb") as fh:
        return api.post("/api/template", files={"file": (nome or path.name, fh, XLSX)})


def test_upload_exige_sessao(client, auth):
    client.headers.update(auth)
    assert enviar(client, MERC).status_code == 409


def test_upload_mercadorias(api):
    antes = sha256_file(MERC)
    r = enviar(api, MERC)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["file"]["file_name"] == "TEMPLATE_MERCADORIAS.xlsx"
    assert d["file"]["sha256"] == antes
    assert d["original_intact"] is True
    assert d["sheet"]["name"] == "Mercadorias"
    assert d["sheet"]["layout"]["data_start_row"] == 3
    assert d["profile"] == {"perfil_id": "mercadorias", "nome": "Mercadorias", "exato": True, "diferencas": []}
    assert len(d["variables"]) == 48
    ean = next(v for v in d["variables"] if v["chave"] == "gtin_ean")
    assert ean["coluna"] == "D" and ean["regras"]["comprimentos"] == [8, 13, 14]
    # O arquivo enviado não foi tocado.
    assert sha256_file(MERC) == antes


def test_original_na_sessao_e_somente_leitura(api):
    enviar(api, MERC)
    session = api.app.state.sessions.current()
    original = session.temp_dir / "template" / "template_original.xlsx"
    assert original.is_file()
    assert not os.stat(original).st_mode & stat.S_IWRITE


def test_template_sem_perfil_usa_variaveis_genericas(api):
    d = enviar(api, FIX / "TEMPLATE_CLIENTES.xlsx").json()
    assert d["profile"] is None
    assert len(d["variables"]) == 26
    assert sum(1 for v in d["variables"] if v["obrigatorio"]) == 13


def test_ajuste_manual_de_linhas(api):
    enviar(api, MERC)
    d = api.put("/api/template/sheet", json={"sheet": "Mercadorias", "header_row": 1, "data_start_row": 5}).json()
    assert d["sheet"]["layout"]["data_start_row"] == 5
    assert d["sheet"]["layout"]["pattern"] == "manual"
    r = api.put("/api/template/sheet", json={"sheet": "Mercadorias", "header_row": 3, "data_start_row": 2})
    assert r.status_code == 422
    assert api.put("/api/template/sheet", json={"sheet": "Nao existe"}).status_code == 422
    # Voltar ao automático
    d = api.put("/api/template/sheet", json={"sheet": "Mercadorias"}).json()
    assert d["sheet"]["layout"]["data_start_row"] == 3


def test_arquivo_invalido(api, tmp_path):
    f = tmp_path / "x.xlsx"
    f.write_bytes(b"nao sou excel")
    r = enviar(api, f)
    assert r.status_code == 422
    assert api.get("/api/template").json()["template"] is None


def test_remover_e_nova_importacao_limpam_template(api):
    enviar(api, MERC)
    folder = api.app.state.sessions.current().temp_dir / "template"
    assert folder.is_dir()
    assert api.delete("/api/template").json() == {"removed": True}
    assert not folder.exists()

    enviar(api, MERC)
    old = api.app.state.sessions.current().temp_dir
    api.post("/api/sessions")
    assert not old.exists()  # arquivos somente leitura também são apagados
    assert api.get("/api/template").json()["template"] is None


def test_lista_de_perfis(api):
    perfis = api.get("/api/template/profiles").json()["profiles"]
    assert {"id": "mercadorias", "nome": "Mercadorias", "aba": "Mercadorias", "variaveis": 48, "versao": 1} in perfis
