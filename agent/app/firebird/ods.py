"""Leitura do cabeçalho de um arquivo Firebird (.FDB/.GDB) sem abri-lo no Firebird.

Só os primeiros bytes da página de cabeçalho são lidos, em modo binário somente
leitura. Isso permite informar a versão do formato (ODS) antes de qualquer conexão
e dar uma mensagem clara quando o arquivo é de uma versão não suportada.

Layout (ods.h, Firebird 2.x), little-endian:
    0   pag_type (1 = página de cabeçalho)
    16  hdr_page_size        USHORT
    18  hdr_ods_version      USHORT (bit 0x8000 = ODS do Firebird)
    28  hdr_oldest_transaction SLONG
    32  hdr_oldest_active    SLONG
    36  hdr_next_transaction SLONG
    62  hdr_ods_minor        USHORT
"""

from __future__ import annotations

import struct
from dataclasses import asdict, dataclass
from pathlib import Path

HEADER_PAGE_TYPE = 1
FIREBIRD_ODS_FLAG = 0x8000
VALID_PAGE_SIZES = {1024, 2048, 4096, 8192, 16384, 32768}

# ODS → versão do Firebird que criou/usa esse formato.
ODS_LABELS = {
    (10, 0): "Firebird 1.0",
    (10, 1): "Firebird 1.5",
    (11, 0): "Firebird 2.0",
    (11, 1): "Firebird 2.1",
    (11, 2): "Firebird 2.5",
    (12, 0): "Firebird 3.0",
    (13, 0): "Firebird 4.0",
    (13, 1): "Firebird 5.0",
}

# Formatos que um servidor/cliente Firebird 2.5 consegue abrir.
SUPPORTED_ODS_MAJOR = {10, 11}


class NotAFirebirdFile(ValueError):
    pass


@dataclass(frozen=True)
class HeaderInfo:
    ods_major: int
    ods_minor: int
    page_size: int
    oldest_transaction: int
    oldest_active: int
    next_transaction: int

    @property
    def ods(self) -> str:
        return f"{self.ods_major}.{self.ods_minor}"

    @property
    def firebird_version(self) -> str:
        label = ODS_LABELS.get((self.ods_major, self.ods_minor))
        if label:
            return label
        by_major = {10: "Firebird 1.x", 11: "Firebird 2.x", 12: "Firebird 3.0", 13: "Firebird 4.0 ou superior"}
        return by_major.get(self.ods_major, "versão desconhecida")

    @property
    def supported(self) -> bool:
        return self.ods_major in SUPPORTED_ODS_MAJOR

    @property
    def transaction_gap(self) -> int:
        """Distância entre a próxima transação e a mais antiga de interesse.

        Um valor alto indica muitas versões antigas de registros ("lixo"), que a
        coleta de lixo cooperativa tentaria limpar durante leituras — por isso o
        agente conecta com ``no_gc``.
        """
        return max(0, self.next_transaction - self.oldest_transaction)

    def public(self) -> dict:
        data = asdict(self)
        data.update(
            ods=self.ods,
            firebird_version=self.firebird_version,
            supported=self.supported,
            transaction_gap=self.transaction_gap,
        )
        return data


def parse_header(raw: bytes) -> HeaderInfo:
    if len(raw) < 64 or raw[0] != HEADER_PAGE_TYPE:
        raise NotAFirebirdFile("O arquivo não é um banco Firebird válido.")
    page_size, ods_raw = struct.unpack_from("<HH", raw, 16)
    oit, oat, nxt = struct.unpack_from("<iii", raw, 28)
    (ods_minor,) = struct.unpack_from("<H", raw, 62)
    if page_size not in VALID_PAGE_SIZES or not ods_raw & FIREBIRD_ODS_FLAG:
        raise NotAFirebirdFile("O arquivo não é um banco Firebird válido.")
    return HeaderInfo(
        ods_major=ods_raw & ~FIREBIRD_ODS_FLAG,
        ods_minor=ods_minor,
        page_size=page_size,
        oldest_transaction=oit,
        oldest_active=oat,
        next_transaction=nxt,
    )


def read_header(path: Path) -> HeaderInfo:
    with open(path, "rb") as fh:  # somente leitura
        return parse_header(fh.read(64))
