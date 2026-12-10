"""Leitura da estrutura do banco a partir das tabelas de sistema do Firebird.

Fontes: RDB$RELATIONS, RDB$RELATION_FIELDS, RDB$FIELDS, RDB$CHARACTER_SETS,
RDB$RELATION_CONSTRAINTS, RDB$REF_CONSTRAINTS, RDB$INDICES e RDB$INDEX_SEGMENTS.
As mesmas tabelas existem do Firebird 1.5 ao 5.0.

Todos os nomes vindos do Firebird (CHAR com espaços à direita) são normalizados com
``strip``. O resultado é um ``Schema`` imutável, lido uma vez por conexão e usado para
validar qualquer identificador antes de montar SQL.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass, field

from app.firebird.driver import ReadOnlyConnection

# RDB$FIELDS.RDB$FIELD_TYPE
_INTEGER_TYPES = {7: "SMALLINT", 8: "INTEGER", 16: "BIGINT"}
_SIMPLE_TYPES = {
    9: "QUAD",
    10: "FLOAT",
    11: "D_FLOAT",
    12: "DATE",
    13: "TIME",
    23: "BOOLEAN",
    27: "DOUBLE PRECISION",
    35: "TIMESTAMP",
    45: "BLOB_ID",
}
_TEXT_TYPES = {14: "CHAR", 37: "VARCHAR", 40: "CSTRING"}
_BLOB = 261

# Categoria usada pela interface e, nas próximas fases, pelas conversões.
CATEGORY_INTEGER = "inteiro"
CATEGORY_DECIMAL = "decimal"
CATEGORY_FLOAT = "real"
CATEGORY_TEXT = "texto"
CATEGORY_DATE = "data"
CATEGORY_TIME = "hora"
CATEGORY_DATETIME = "data_hora"
CATEGORY_BOOLEAN = "logico"
CATEGORY_BLOB_TEXT = "texto_longo"
CATEGORY_BINARY = "binario"
CATEGORY_OTHER = "outro"

RELATION_TYPES = {0: "tabela", 1: "view", 2: "externa", 3: "virtual", 4: "temporaria", 5: "temporaria"}


@dataclass(frozen=True)
class FieldType:
    sql: str
    category: str
    scale: int = 0  # casas decimais (NUMERIC/DECIMAL)


def describe_type(
    field_type: int | None,
    sub_type: int | None,
    length: int | None,
    precision: int | None,
    scale: int | None,
    char_length: int | None,
    charset: str | None,
) -> FieldType:
    """Converte a codificação interna do Firebird em um tipo SQL legível."""
    scale = scale or 0
    sub_type = sub_type or 0

    if field_type in _INTEGER_TYPES:
        if scale < 0 or sub_type in (1, 2):
            kind = "DECIMAL" if sub_type == 2 else "NUMERIC"
            prec = precision or {7: 4, 8: 9, 16: 18}[field_type]
            return FieldType(f"{kind}({prec},{-scale})", CATEGORY_DECIMAL, -scale)
        return FieldType(_INTEGER_TYPES[field_type], CATEGORY_INTEGER)

    if field_type == 27 and scale < 0:  # NUMERIC em dialeto 1
        return FieldType(f"NUMERIC({precision or 15},{-scale})", CATEGORY_DECIMAL, -scale)

    if field_type in _SIMPLE_TYPES:
        name = _SIMPLE_TYPES[field_type]
        category = {
            10: CATEGORY_FLOAT,
            11: CATEGORY_FLOAT,
            27: CATEGORY_FLOAT,
            12: CATEGORY_DATE,
            13: CATEGORY_TIME,
            35: CATEGORY_DATETIME,
            23: CATEGORY_BOOLEAN,
        }.get(field_type, CATEGORY_OTHER)
        return FieldType(name, category)

    if field_type in _TEXT_TYPES:
        size = char_length or length or 0
        cs = f" CHARACTER SET {charset}" if charset else ""
        category = CATEGORY_BINARY if charset == "OCTETS" else CATEGORY_TEXT
        return FieldType(f"{_TEXT_TYPES[field_type]}({size}){cs}", category)

    if field_type == _BLOB:
        if sub_type == 1:
            cs = f" CHARACTER SET {charset}" if charset else ""
            return FieldType(f"BLOB SUB_TYPE TEXT{cs}", CATEGORY_BLOB_TEXT)
        return FieldType(f"BLOB SUB_TYPE {sub_type}", CATEGORY_BINARY)

    return FieldType(f"TIPO {field_type}", CATEGORY_OTHER)


@dataclass(frozen=True)
class Column:
    name: str
    position: int
    type: str
    category: str
    nullable: bool
    domain: str | None
    computed: bool
    description: str | None
    scale: int = 0


@dataclass(frozen=True)
class ForeignKey:
    name: str
    table: str
    columns: tuple[str, ...]
    ref_table: str
    ref_columns: tuple[str, ...]
    on_update: str
    on_delete: str


@dataclass(frozen=True)
class Index:
    name: str
    columns: tuple[str, ...]
    unique: bool
    descending: bool
    active: bool


@dataclass
class Relation:
    name: str
    kind: str
    description: str | None
    columns: list[Column] = field(default_factory=list)
    primary_key: tuple[str, ...] = ()
    unique_keys: list[tuple[str, ...]] = field(default_factory=list)
    indexes: list[Index] = field(default_factory=list)

    def column(self, name: str) -> Column | None:
        return next((c for c in self.columns if c.name == name), None)


@dataclass
class Schema:
    relations: dict[str, Relation]
    foreign_keys: list[ForeignKey]

    def get(self, name: str) -> Relation | None:
        return self.relations.get(name)

    def outgoing(self, table: str) -> list[ForeignKey]:
        return [fk for fk in self.foreign_keys if fk.table == table]

    def incoming(self, table: str) -> list[ForeignKey]:
        return [fk for fk in self.foreign_keys if fk.ref_table == table]

    # ----------------------------------------------------------------- saída
    def summary(self) -> list[dict]:
        out_count: dict[str, int] = defaultdict(int)
        in_count: dict[str, int] = defaultdict(int)
        for fk in self.foreign_keys:
            out_count[fk.table] += 1
            in_count[fk.ref_table] += 1
        return [
            {
                "name": r.name,
                "kind": r.kind,
                "description": r.description,
                "columns": len(r.columns),
                "has_primary_key": bool(r.primary_key),
                "foreign_keys": out_count[r.name],
                "referenced_by": in_count[r.name],
            }
            for r in sorted(self.relations.values(), key=lambda r: r.name)
        ]

    def detail(self, name: str) -> dict | None:
        r = self.get(name)
        if not r:
            return None
        fk_columns = {c for fk in self.outgoing(name) for c in fk.columns}
        return {
            "name": r.name,
            "kind": r.kind,
            "description": r.description,
            "primary_key": list(r.primary_key),
            "unique_keys": [list(u) for u in r.unique_keys],
            "columns": [
                {**asdict(c), "primary_key": c.name in r.primary_key, "foreign_key": c.name in fk_columns}
                for c in r.columns
            ],
            "foreign_keys": [_fk(fk) for fk in self.outgoing(name)],
            "referenced_by": [_fk(fk) for fk in self.incoming(name)],
            "indexes": [{**asdict(i), "columns": list(i.columns)} for i in r.indexes],
        }

    def relationships(self) -> list[dict]:
        return [_fk(fk) for fk in self.foreign_keys]


def _fk(fk: ForeignKey) -> dict:
    return {**asdict(fk), "columns": list(fk.columns), "ref_columns": list(fk.ref_columns)}


def _s(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, bytes):
        value = value.decode("cp1252", errors="replace")
    value = str(value).strip()
    return value or None


# --------------------------------------------------------------------------- leitura
_SQL_RELATIONS = """
SELECT r.RDB$RELATION_NAME, COALESCE(r.RDB$RELATION_TYPE,
       CASE WHEN r.RDB$VIEW_BLR IS NULL THEN 0 ELSE 1 END), r.RDB$DESCRIPTION
FROM RDB$RELATIONS r
WHERE COALESCE(r.RDB$SYSTEM_FLAG, 0) = 0
"""

_SQL_COLUMNS = """
SELECT rf.RDB$RELATION_NAME, rf.RDB$FIELD_NAME, rf.RDB$FIELD_POSITION,
       COALESCE(rf.RDB$NULL_FLAG, f.RDB$NULL_FLAG, 0),
       f.RDB$FIELD_TYPE, f.RDB$FIELD_SUB_TYPE, f.RDB$FIELD_LENGTH,
       f.RDB$FIELD_PRECISION, f.RDB$FIELD_SCALE, f.RDB$CHARACTER_LENGTH,
       cs.RDB$CHARACTER_SET_NAME, rf.RDB$FIELD_SOURCE,
       CASE WHEN f.RDB$COMPUTED_BLR IS NULL THEN 0 ELSE 1 END,
       rf.RDB$DESCRIPTION
FROM RDB$RELATION_FIELDS rf
JOIN RDB$RELATIONS r ON r.RDB$RELATION_NAME = rf.RDB$RELATION_NAME
JOIN RDB$FIELDS f ON f.RDB$FIELD_NAME = rf.RDB$FIELD_SOURCE
LEFT JOIN RDB$CHARACTER_SETS cs ON cs.RDB$CHARACTER_SET_ID = f.RDB$CHARACTER_SET_ID
WHERE COALESCE(r.RDB$SYSTEM_FLAG, 0) = 0
ORDER BY rf.RDB$RELATION_NAME, rf.RDB$FIELD_POSITION
"""

_SQL_KEYS = """
SELECT rc.RDB$RELATION_NAME, rc.RDB$CONSTRAINT_NAME, rc.RDB$CONSTRAINT_TYPE,
       s.RDB$FIELD_NAME, s.RDB$FIELD_POSITION
FROM RDB$RELATION_CONSTRAINTS rc
JOIN RDB$INDEX_SEGMENTS s ON s.RDB$INDEX_NAME = rc.RDB$INDEX_NAME
WHERE rc.RDB$CONSTRAINT_TYPE IN ('PRIMARY KEY', 'UNIQUE')
ORDER BY rc.RDB$RELATION_NAME, rc.RDB$CONSTRAINT_NAME, s.RDB$FIELD_POSITION
"""

_SQL_FOREIGN_KEYS = """
SELECT rc.RDB$CONSTRAINT_NAME, rc.RDB$RELATION_NAME, s.RDB$FIELD_NAME,
       rc2.RDB$RELATION_NAME, s2.RDB$FIELD_NAME,
       refc.RDB$UPDATE_RULE, refc.RDB$DELETE_RULE, s.RDB$FIELD_POSITION
FROM RDB$RELATION_CONSTRAINTS rc
JOIN RDB$REF_CONSTRAINTS refc ON refc.RDB$CONSTRAINT_NAME = rc.RDB$CONSTRAINT_NAME
JOIN RDB$RELATION_CONSTRAINTS rc2 ON rc2.RDB$CONSTRAINT_NAME = refc.RDB$CONST_NAME_UQ
JOIN RDB$INDEX_SEGMENTS s ON s.RDB$INDEX_NAME = rc.RDB$INDEX_NAME
JOIN RDB$INDEX_SEGMENTS s2 ON s2.RDB$INDEX_NAME = rc2.RDB$INDEX_NAME
                         AND s2.RDB$FIELD_POSITION = s.RDB$FIELD_POSITION
WHERE rc.RDB$CONSTRAINT_TYPE = 'FOREIGN KEY'
ORDER BY rc.RDB$CONSTRAINT_NAME, s.RDB$FIELD_POSITION
"""

_SQL_INDEXES = """
SELECT i.RDB$RELATION_NAME, i.RDB$INDEX_NAME, COALESCE(i.RDB$UNIQUE_FLAG, 0),
       COALESCE(i.RDB$INDEX_TYPE, 0), COALESCE(i.RDB$INDEX_INACTIVE, 0),
       s.RDB$FIELD_NAME, s.RDB$FIELD_POSITION
FROM RDB$INDICES i
JOIN RDB$INDEX_SEGMENTS s ON s.RDB$INDEX_NAME = i.RDB$INDEX_NAME
WHERE COALESCE(i.RDB$SYSTEM_FLAG, 0) = 0
ORDER BY i.RDB$RELATION_NAME, i.RDB$INDEX_NAME, s.RDB$FIELD_POSITION
"""


def read_schema(conn: ReadOnlyConnection) -> Schema:
    """Lê toda a estrutura do banco (somente tabelas de sistema)."""
    relations: dict[str, Relation] = {}
    _, rows = conn.select(_SQL_RELATIONS)
    for name, rtype, desc in rows:
        n = _s(name)
        relations[n] = Relation(name=n, kind=RELATION_TYPES.get(int(rtype or 0), "tabela"), description=_s(desc))

    _, rows = conn.select(_SQL_COLUMNS)
    for (rel, fname, pos, notnull, ftype, sub, length, prec, scale, clen, cs, source, computed, desc) in rows:
        r = relations.get(_s(rel))
        if r is None:
            continue
        t = describe_type(ftype, sub, length, prec, scale, clen, _s(cs))
        domain = _s(source)
        r.columns.append(
            Column(
                name=_s(fname),
                position=int(pos or 0),
                type=t.sql,
                category=t.category,
                nullable=not bool(notnull),
                domain=None if (domain or "").startswith("RDB$") else domain,
                computed=bool(computed),
                description=_s(desc),
                scale=t.scale,
            )
        )

    keys: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    _, rows = conn.select(_SQL_KEYS)
    for rel, cname, ctype, fname, _pos in rows:
        keys[(_s(rel), _s(cname), _s(ctype))].append(_s(fname))
    for (rel, _cname, ctype), cols in keys.items():
        r = relations.get(rel)
        if not r:
            continue
        if ctype == "PRIMARY KEY":
            r.primary_key = tuple(cols)
        else:
            r.unique_keys.append(tuple(cols))

    fk_parts: dict[str, dict] = {}
    _, rows = conn.select(_SQL_FOREIGN_KEYS)
    for cname, rel, fname, ref_rel, ref_fname, upd, dele, _pos in rows:
        part = fk_parts.setdefault(
            _s(cname),
            {"table": _s(rel), "ref_table": _s(ref_rel), "cols": [], "ref_cols": [], "upd": _s(upd), "del": _s(dele)},
        )
        part["cols"].append(_s(fname))
        part["ref_cols"].append(_s(ref_fname))
    foreign_keys = [
        ForeignKey(
            name=name,
            table=p["table"],
            columns=tuple(p["cols"]),
            ref_table=p["ref_table"],
            ref_columns=tuple(p["ref_cols"]),
            on_update=p["upd"] or "RESTRICT",
            on_delete=p["del"] or "RESTRICT",
        )
        for name, p in fk_parts.items()
    ]

    idx: dict[tuple[str, str], dict] = {}
    _, rows = conn.select(_SQL_INDEXES)
    for rel, iname, unique, itype, inactive, fname, _pos in rows:
        entry = idx.setdefault(
            (_s(rel), _s(iname)),
            {"unique": bool(unique), "desc": bool(itype), "active": not bool(inactive), "cols": []},
        )
        entry["cols"].append(_s(fname))
    for (rel, iname), e in idx.items():
        r = relations.get(rel)
        if r:
            r.indexes.append(Index(iname, tuple(e["cols"]), e["unique"], e["desc"], e["active"]))

    return Schema(relations=relations, foreign_keys=foreign_keys)
