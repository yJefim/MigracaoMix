"""Interface de driver Firebird e implementação com ``fdb`` (Firebird 2.5).

Garantias de somente leitura aplicadas a TODA conexão aberta por aqui:

1. Transação padrão read-only, read committed (``isc_tpb_read``): o próprio Firebird
   rejeita qualquer escrita.
2. ``no_gc``: desativa a coleta de lixo cooperativa, que no FB 2.5 grava no arquivo
   durante leituras de tabelas com versões antigas de registros.
3. ``no_db_triggers``: impede que triggers ON CONNECT do banco executem escritas.
   Exige usuário SYSDBA ou dono do banco; sem essa permissão, a conexão é refeita
   sem a opção e isso é informado ao usuário.
4. Todo SQL passa por ``sql_guard.assert_read_only``.

A transação é encerrada (rollback) depois de cada consulta, para não manter uma
transação longa aberta num banco que pode estar em uso por outro sistema.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from app.firebird.sql_guard import assert_read_only

log = logging.getLogger(__name__)

# Códigos de erro do Firebird (gdscode) usados no tratamento.
GDS_NO_PERMISSION = 335544352
GDS_LOGIN = 335544472
GDS_IO_ERROR = 335544344
GDS_BAD_ODS = 335544379
GDS_NETWORK = 335544721
GDS_LOCK_TIMEOUT = 335544510
GDS_BAD_DB_FORMAT = 335544323


class FirebirdError(Exception):
    """Erro de conexão/consulta já traduzido para uma mensagem amigável."""

    def __init__(self, message: str, gdscode: int | None = None) -> None:
        super().__init__(message)
        self.gdscode = gdscode


@dataclass
class ConnectionParams:
    database: Path
    user: str
    password: str
    charset: str | None = None
    host: str | None = None  # None = protocolo local; "localhost" = TCP
    port: int | None = None

    def dsn_description(self) -> str:
        if self.host:
            port = f"/{self.port}" if self.port else ""
            return f"{self.host}{port}:{self.database}"
        return str(self.database)


@dataclass
class ConnectionInfo:
    server_version: str
    ods: str
    sql_dialect: int
    page_size: int
    database_charset: str
    connection_charset: str | None
    user_tables: int
    user_views: int
    no_gc: bool
    no_db_triggers: bool
    read_only_transaction: bool = True

    def public(self) -> dict:
        return self.__dict__.copy()


class ReadOnlyConnection(Protocol):
    info: ConnectionInfo

    def select(self, sql: str, params: Sequence[Any] = (), max_rows: int | None = None) -> tuple[list[str], list[tuple]]: ...

    def iter_select(self, sql: str, params: Sequence[Any] = (), batch_size: int = 1000) -> Iterator[list[tuple]]: ...

    def close(self) -> None: ...


class FirebirdDriver(Protocol):
    name: str

    def connect(self, params: ConnectionParams) -> ReadOnlyConnection: ...


# ---------------------------------------------------------------------------- fdb
def translate_error(exc: Exception, params: ConnectionParams) -> FirebirdError:
    """Converte exceções do fdb em mensagens para o usuário (sem dados sensíveis)."""
    gdscode = None
    args = getattr(exc, "args", ())
    if len(args) >= 3 and isinstance(args[2], int):
        gdscode = args[2]
    text = str(args[0]) if args else str(exc)
    low = text.lower()

    if gdscode == GDS_LOGIN or "user name and password" in low:
        msg = "Usuário ou senha inválidos."
    elif gdscode == GDS_BAD_ODS or "unsupported on-disk structure" in low:
        msg = "O arquivo é de uma versão do Firebird diferente da suportada (2.5)."
    elif gdscode == GDS_LOCK_TIMEOUT or "being used by another process" in low or "lock time-out" in low:
        msg = "O arquivo está em uso por outro processo e não pôde ser aberto neste modo."
    elif gdscode == GDS_NETWORK or "unable to complete network request" in low:
        msg = "Não foi possível falar com o servidor Firebird. Verifique se o serviço está em execução."
    elif gdscode == GDS_IO_ERROR or "i/o error" in low:
        msg = "O Firebird não conseguiu ler o arquivo. Verifique o caminho e as permissões."
    elif gdscode == GDS_BAD_DB_FORMAT or "not a valid database" in low:
        msg = "O arquivo não é um banco Firebird válido."
    elif "charset" in low or "character set" in low:
        msg = "Charset inválido ou não suportado."
    else:
        msg = "Falha ao conectar ao Firebird."
    log.warning("Erro Firebird (gdscode=%s) em %s", gdscode, params.database.name)
    return FirebirdError(msg, gdscode)


def translate_query_error(exc: Exception) -> FirebirdError:
    """Erros durante consultas (a conexão já está aberta)."""
    args = getattr(exc, "args", ())
    text = (str(args[0]) if args else str(exc)).lower()
    gdscode = _gdscode(exc)
    if "transliterate" in text or "malformed string" in text:
        msg = (
            "Alguns caracteres não puderam ser convertidos pelo charset da conexão. "
            "Reconecte escolhendo outro charset (em bancos brasileiros, normalmente WIN1252)."
        )
    elif "truncation" in text or "string right" in text or "too long" in text:
        msg = "Um valor informado (ex.: em filtro ou condição) é maior do que o campo do banco permite."
    elif "conversion error" in text:
        msg = "Um valor informado (ex.: em filtro ou condição) não é compatível com o tipo do campo."
    elif "lock conflict" in text or "deadlock" in text:
        msg = "Registro bloqueado por outra transação. Tente novamente."
    elif "connection shutdown" in text or "connection lost" in text or "network" in text:
        msg = "A conexão com o Firebird foi perdida. Conecte novamente."
    else:
        msg = "Falha ao ler os dados do Firebird."
    log.warning("Erro em consulta Firebird (gdscode=%s)", gdscode)
    return FirebirdError(msg, gdscode)


class _FdbConnection:
    def __init__(self, con: Any, info: ConnectionInfo) -> None:
        self._con = con
        self._lock = threading.RLock()
        self.info = info

    def select(self, sql: str, params: Sequence[Any] = (), max_rows: int | None = None):
        assert_read_only(sql)
        with self._lock:
            cur = self._con.cursor()
            try:
                cur.execute(sql, tuple(params))
                columns = [d[0] for d in (cur.description or [])]
                rows = cur.fetchmany(max_rows) if max_rows else cur.fetchall()
                return columns, [tuple(r) for r in rows]
            except FirebirdError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise translate_query_error(exc) from None
            finally:
                _fechar(cur)
                self._end_transaction()

    def iter_select(self, sql: str, params: Sequence[Any] = (), batch_size: int = 1000):
        assert_read_only(sql)
        with self._lock:
            cur = self._con.cursor()
            try:
                cur.execute(sql, tuple(params))
                while batch := cur.fetchmany(batch_size):
                    yield [tuple(r) for r in batch]
            except (FirebirdError, GeneratorExit):
                raise
            except Exception as exc:  # noqa: BLE001
                raise translate_query_error(exc) from None
            finally:
                _fechar(cur)
                self._end_transaction()

    def _end_transaction(self) -> None:
        try:
            if self._con.main_transaction.active:
                self._con.rollback()
        except Exception:  # noqa: BLE001
            log.debug("rollback ignorado", exc_info=True)

    def close(self) -> None:
        with self._lock:
            try:
                self._end_transaction()
                self._con.close()
            except Exception:  # noqa: BLE001
                log.debug("close ignorado", exc_info=True)


class FdbDriver:
    """Driver para Firebird 2.x usando a biblioteca ``fdb``."""

    name = "fdb"

    def __init__(self, client_library: Path) -> None:
        self.client_library = client_library

    def _raw_connect(self, params: ConnectionParams, no_db_triggers: bool):
        import fdb  # noqa: PLC0415 — importado só quando há biblioteca cliente

        return fdb.connect(
            host=params.host,
            port=params.port,
            database=str(params.database),
            user=params.user,
            password=params.password,
            charset=params.charset or None,
            isolation_level=fdb.ISOLATION_LEVEL_READ_COMMITED_RO,
            fb_library_name=str(self.client_library),
            no_gc=1,
            no_db_triggers=1 if no_db_triggers else None,
        )

    def connect(self, params: ConnectionParams) -> ReadOnlyConnection:
        no_db_triggers = True
        try:
            try:
                con = self._raw_connect(params, no_db_triggers=True)
            except Exception as exc:  # noqa: BLE001
                if _gdscode(exc) != GDS_NO_PERMISSION:
                    raise
                log.warning("Usuário sem permissão para no_db_triggers; conectando sem a opção.")
                no_db_triggers = False
                con = self._raw_connect(params, no_db_triggers=False)
        except Exception as exc:  # noqa: BLE001
            raise translate_error(exc, params) from None

        try:
            info = self._read_info(con, params, no_db_triggers)
        except Exception as exc:  # noqa: BLE001
            con.close()
            raise translate_error(exc, params) from None
        return _FdbConnection(con, info)

    @staticmethod
    def _read_info(con: Any, params: ConnectionParams, no_db_triggers: bool) -> ConnectionInfo:
        cur = con.cursor()
        try:
            cur.execute("SELECT RDB$CHARACTER_SET_NAME FROM RDB$DATABASE")
            charset = (cur.fetchone()[0] or "NONE").strip()
            cur.execute(
                "SELECT "
                "SUM(CASE WHEN RDB$VIEW_BLR IS NULL THEN 1 ELSE 0 END), "
                "SUM(CASE WHEN RDB$VIEW_BLR IS NULL THEN 0 ELSE 1 END) "
                "FROM RDB$RELATIONS WHERE COALESCE(RDB$SYSTEM_FLAG, 0) = 0"
            )
            tables, views = cur.fetchone()
        finally:
            cur.close()
            con.rollback()
        return ConnectionInfo(
            server_version=str(getattr(con, "firebird_version", "") or con.server_version),
            ods=f"{con.ods_version}.{con.ods_minor_version}",
            sql_dialect=int(con.sql_dialect),
            page_size=int(con.page_size),
            database_charset=charset,
            connection_charset=params.charset or None,
            user_tables=int(tables or 0),
            user_views=int(views or 0),
            no_gc=True,
            no_db_triggers=no_db_triggers,
        )


def _fechar(cur: Any) -> None:
    """Fecha o cursor sem mascarar o erro original (o fdb pode falhar ao fechar)."""
    try:
        cur.close()
    except Exception:  # noqa: BLE001
        log.debug("close do cursor ignorado", exc_info=True)


def _gdscode(exc: Exception) -> int | None:
    args = getattr(exc, "args", ())
    return args[2] if len(args) >= 3 and isinstance(args[2], int) else None
