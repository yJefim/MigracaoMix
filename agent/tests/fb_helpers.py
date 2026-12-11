"""Banco Firebird de teste, criado do zero em pasta temporária.

Usado só nos testes automatizados. Cobre os casos do explorador: chaves primárias
simples e compostas, chaves estrangeiras, view, índice, campo único, comentários,
tipos numéricos/data/texto longo e uma tabela com nome entre aspas.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from pathlib import Path

from app.core.config import Settings
from app.firebird.client_library import locate

CLIENT = locate(None, Settings().firebird_vendor_dir)

DDL = [
    """CREATE TABLE CLIENTES (
        ID INTEGER NOT NULL PRIMARY KEY,
        NOME VARCHAR(60),
        LIMITE NUMERIC(15,2),
        NASCIMENTO DATE,
        OBS BLOB SUB_TYPE 1,
        ATIVO CHAR(1) DEFAULT 'S')""",
    """CREATE TABLE PRODUTOS (
        CODIGO VARCHAR(14) NOT NULL PRIMARY KEY,
        DESCRICAO VARCHAR(80) NOT NULL UNIQUE,
        PRECO NUMERIC(15,4))""",
    """CREATE TABLE VENDAS (
        ID INTEGER NOT NULL PRIMARY KEY,
        CLIENTE_ID INTEGER REFERENCES CLIENTES(ID),
        DATA TIMESTAMP,
        TOTAL NUMERIC(15,2))""",
    """CREATE TABLE VENDAS_ITENS (
        VENDA_ID INTEGER NOT NULL,
        ITEM SMALLINT NOT NULL,
        PRODUTO VARCHAR(14) REFERENCES PRODUTOS(CODIGO),
        QTD DOUBLE PRECISION,
        CONSTRAINT PK_VENDAS_ITENS PRIMARY KEY (VENDA_ID, ITEM),
        CONSTRAINT FK_ITENS_VENDA FOREIGN KEY (VENDA_ID) REFERENCES VENDAS(ID) ON DELETE CASCADE)""",
    'CREATE TABLE "Tabela Mista" ("Coluna" INTEGER, "Outra ""Aspas""" VARCHAR(10))',
    "CREATE INDEX IX_VENDAS_DATA ON VENDAS(DATA)",
    """CREATE VIEW V_VENDAS AS
        SELECT v.ID, c.NOME, v.TOTAL FROM VENDAS v JOIN CLIENTES c ON c.ID = v.CLIENTE_ID""",
    "COMMENT ON TABLE CLIENTES IS 'Cadastro de clientes'",
    "COMMENT ON COLUMN CLIENTES.LIMITE IS 'Limite de credito'",
    "CREATE GENERATOR G_TESTE",
]

TOTAL_CLIENTES = 2500


def create_test_db(path: Path) -> Path:
    import fdb

    con = fdb.create_database(
        f"CREATE DATABASE '{path}' USER 'SYSDBA' PASSWORD 'masterkey' DEFAULT CHARACTER SET WIN1252",
        fb_library_name=str(CLIENT.path),
        charset="WIN1252",
    )
    cur = con.cursor()
    for ddl in DDL:
        cur.execute(ddl)
        con.commit()
    cur.executemany(
        "INSERT INTO CLIENTES (ID, NOME, LIMITE, NASCIMENTO, OBS) VALUES (?, ?, ?, ?, ?)",
        [
            (i, f"Cliente {i} ação", Decimal("1500.50"), dt.date(1990, 1, 1), "observação " * 100 if i == 1 else None)
            for i in range(1, TOTAL_CLIENTES + 1)
        ],
    )
    cur.execute("INSERT INTO PRODUTOS VALUES ('789100', 'Café 500g', 12.9)")
    cur.execute("INSERT INTO VENDAS VALUES (1, 1, '2026-12-10 10:30:00', 25.80)")
    cur.execute("INSERT INTO VENDAS_ITENS VALUES (1, 1, '789100', 2)")
    cur.execute('INSERT INTO "Tabela Mista" VALUES (1, \'x\')')
    con.commit()
    con.close()
    return path


# --------------------------------------------------------------------------- banco estilo PDV
PDV_DDL = [
    "CREATE TABLE SECAO (SEC_COD INTEGER NOT NULL PRIMARY KEY, SEC_DESCRICAO VARCHAR(40))",
    """CREATE TABLE PRODUTO (
        PRO_COD INTEGER NOT NULL PRIMARY KEY,
        PRO_DESCRICAO VARCHAR(60),
        PRO_CODBARRA VARCHAR(14),
        PRO_UNIDADE VARCHAR(6),
        PRO_NCM VARCHAR(10),
        PRO_PRVENDA NUMERIC(15,4),
        PRO_PRCUSTO NUMERIC(15,4),
        PRO_CSOSN VARCHAR(3),
        PRO_BALANCA CHAR(1),
        PRO_ATIVO CHAR(1),
        SEC_COD INTEGER)""",  # sem FK declarada: só o nome liga à SECAO
    """CREATE TABLE ESTOQUE (
        PRO_COD INTEGER NOT NULL REFERENCES PRODUTO(PRO_COD),
        LOJA INTEGER NOT NULL,
        QTD NUMERIC(15,3),
        CONSTRAINT PK_ESTOQUE PRIMARY KEY (PRO_COD, LOJA))""",
]

PDV_PRODUTOS = [
    # cod, descrição,          ean,             un,   ncm,        venda,    custo,   csosn, bal, ativo, seção
    (1, "ARROZ 5KG", "7891000100103", "UN", "10063021", "12.9", "8.5", "102", "N", "S", 1),
    (2, "BANANA KG", None, "KG", "8039000", "5", None, "102", "S", "S", 2),
    (3, "AÇÚCAR 1KG", "78910001", None, "1701999", "3.456", "2.1", "500", None, "S", None),
    (4, "SABÃO", "7891000100110", "CX", "34011190", "10", "7", "900", "N", "S", 1),
    (5, "PRODUTO INATIVO", None, "UN", "22021000", "1", None, "60", "N", "N", 1),
]


def create_pdv_db(path: Path) -> Path:
    import fdb

    con = fdb.create_database(
        f"CREATE DATABASE '{path}' USER 'SYSDBA' PASSWORD 'masterkey' DEFAULT CHARACTER SET WIN1252",
        fb_library_name=str(CLIENT.path),
        charset="WIN1252",
    )
    cur = con.cursor()
    for ddl in PDV_DDL:
        cur.execute(ddl)
        con.commit()
    cur.executemany("INSERT INTO SECAO VALUES (?, ?)", [(1, "MERCEARIA"), (2, "HORTIFRUTI")])
    cur.executemany("INSERT INTO PRODUTO VALUES (?,?,?,?,?,?,?,?,?,?,?)", PDV_PRODUTOS)
    estoque = [(p, 1, Decimal("10.5")) for p in range(1, 6)] + [(1, 2, Decimal("3")), (2, 2, Decimal("4"))]
    cur.executemany("INSERT INTO ESTOQUE VALUES (?, ?, ?)", estoque)
    con.commit()
    con.close()
    return path
