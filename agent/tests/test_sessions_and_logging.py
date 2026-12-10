from __future__ import annotations

import logging
from datetime import timedelta

from app.core.logging import RedactingFilter, redact
from app.sessions.manager import SESSION_DIR_PREFIX, SessionManager


def test_finalizadores_executados_e_pasta_removida(tmp_path):
    mgr = SessionManager(tmp_path, ttl=timedelta(minutes=5))
    s = mgr.start()
    chamado: list[str] = []
    s.add_finalizer(lambda: chamado.append("fechar conexão"))
    (s.temp_dir / "intermediario.tmp").write_text("x")
    mgr.end(s.id)
    assert chamado == ["fechar conexão"]
    assert not s.temp_dir.exists()


def test_finalizador_com_erro_nao_impede_limpeza(tmp_path):
    mgr = SessionManager(tmp_path, ttl=timedelta(minutes=5))
    s = mgr.start()
    s.add_finalizer(lambda: 1 / 0)
    mgr.end(s.id)
    assert not s.temp_dir.exists()


def test_expira_sessao_inativa(tmp_path):
    mgr = SessionManager(tmp_path, ttl=timedelta(seconds=0))
    s = mgr.start()
    s.last_activity -= timedelta(seconds=1)
    assert mgr.expire_idle() is True
    assert mgr.current() is None
    assert not s.temp_dir.exists()


def test_varredura_remove_somente_pastas_de_sessao(tmp_path):
    (tmp_path / f"{SESSION_DIR_PREFIX}antiga").mkdir()
    (tmp_path / "outra-pasta").mkdir()
    mgr = SessionManager(tmp_path, ttl=timedelta(minutes=5))
    ativa = mgr.start()
    assert mgr.sweep_orphans() == 1
    assert (tmp_path / "outra-pasta").exists()
    assert ativa.temp_dir.exists()


def test_redacao_de_dados_sensiveis():
    texto = 'user=SYSDBA password=masterkey senha: "123" Authorization: Bearer abc.def token=xyz'
    limpo = redact(texto)
    for segredo in ("masterkey", "123", "abc.def", "xyz"):
        assert segredo not in limpo
    assert "SYSDBA" in limpo


def test_filtro_de_log(caplog):
    logger = logging.getLogger("teste.redacao")
    logger.addFilter(RedactingFilter())
    with caplog.at_level(logging.INFO):
        logger.info("conectando com password=%s", "masterkey")
    assert "masterkey" not in caplog.text
