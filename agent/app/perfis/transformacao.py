"""Transformações aplicadas a cada valor antes de ir para a planilha.

Ordem, para cada variável de cada linha:
1. envio opcional desligado (ex.: estoque)  → célula fica vazia;
2. normalização (texto sem espaços nas pontas; lógico → T/F; só dígitos, se a variável pedir);
3. conversão CSOSN → CST, pela tabela escolhida pelo usuário;
4. vazio → numeração automática (código) ou valor padrão (UN, GERAL, F);
5. zeros à esquerda (NCM com 8 dígitos; EAN até 8, 13 ou 14);
6. casas decimais fixas (preço com 2 casas);
7. validação final pelas regras da variável.

Cada ajuste feito é registrado em ``ajustes`` para o relatório da migração, e cada
problema que sobrar vai em ``problemas``.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from app.perfis.modelo import Problema, Variavel, validar_valor

# Códigos do Simples Nacional (CSOSN), que não existem como CST do regime normal.
CSOSN = {"101", "102", "103", "201", "202", "203", "300", "400", "500", "900"}

# Sugestão inicial de conversão — o usuário sempre confirma ou altera na tela.
SUGESTAO_CSOSN_CST = {
    "101": "00",
    "102": "00",
    "103": "40",
    "201": "10",
    "202": "10",
    "203": "10",
    "300": "41",
    "400": "40",
    "500": "60",
    "900": "90",
}

_VERDADEIRO = {"t", "s", "sim", "y", "yes", "true", "1", "v"}
_FALSO = {"f", "n", "nao", "não", "no", "false", "0"}


class Sequencia:
    """Numeração automática 1, 2, 3… que pula códigos já usados por outras linhas."""

    def __init__(self, usados: Iterable[Any] = (), inicio: int = 1) -> None:
        self._usados = {str(u).strip() for u in usados if u not in (None, "")}
        self._proximo = inicio

    def proximo(self) -> str:
        while str(self._proximo) in self._usados:
            self._proximo += 1
        valor = str(self._proximo)
        self._usados.add(valor)
        self._proximo += 1
        return valor


@dataclass
class Contexto:
    sequencias: dict[str, Sequencia] = field(default_factory=dict)
    csosn_para_cst: dict[str, str] = field(default_factory=dict)
    envio: dict[str, bool] = field(default_factory=dict)  # chave → enviar? (envio opcional)

    def sequencia(self, chave: str) -> Sequencia:
        return self.sequencias.setdefault(chave, Sequencia())


@dataclass
class Resultado:
    valor: Any
    ajustes: list[str] = field(default_factory=list)
    problemas: list[Problema] = field(default_factory=list)


def _vazio(valor: Any) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def _como_texto(valor: Any) -> str:
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    if isinstance(valor, Decimal) and valor == valor.to_integral_value():
        return str(valor.quantize(Decimal(1)))
    return str(valor).strip()


def aplicar(v: Variavel, valor: Any, ctx: Contexto) -> Resultado:
    r = Resultado(valor=valor)

    # 1. Envio opcional desligado
    if v.envio_opcional and not ctx.envio.get(v.chave, True):
        r.valor = None
        return r

    # 2. Normalização
    if isinstance(r.valor, str):
        r.valor = r.valor.strip()
    if v.tipo == "logico" and not _vazio(r.valor):
        chave = (
            ("t" if r.valor else "f") if isinstance(r.valor, bool) else _como_texto(r.valor).lower()
        )
        if chave in _VERDADEIRO:
            r.valor = "T"
        elif chave in _FALSO:
            r.valor = "F"

    # 2b. Somente números (ex.: código de barras "789-1000.100103" → "7891000100103")
    if v.somente_numeros and not _vazio(r.valor):
        original = _como_texto(r.valor)
        digitos = re.sub(r"\D", "", original)
        if digitos != original:
            r.ajustes.append(
                f"{v.cabecalho} {original!r}: caracteres removidos" + (f" → {digitos}" if digitos else " (ficou vazio)")
            )
        r.valor = digitos or None

    # 3. CSOSN → CST
    if v.conversao == "csosn_cst" and not _vazio(r.valor):
        codigo = _como_texto(r.valor)
        if codigo in ctx.csosn_para_cst:
            r.valor = ctx.csosn_para_cst[codigo]
            r.ajustes.append(f"CSOSN {codigo} convertido para CST {r.valor}")
        elif codigo in CSOSN:
            r.problemas.append(
                Problema(nivel="erro", mensagem=f"{v.cabecalho}: CSOSN {codigo} sem conversão para CST definida.")
            )
            return r

    # 4. Vazio → sequência ou padrão
    if _vazio(r.valor):
        if v.gerar_sequencia:
            r.valor = ctx.sequencia(v.chave).proximo()
            r.ajustes.append(f"{v.cabecalho} vazio: gerado {r.valor}")
        elif v.padrao is not None:
            r.valor = v.padrao
            r.ajustes.append(f"{v.cabecalho} vazio: preenchido com {v.padrao}")

    # 5. Zeros à esquerda
    if v.completar_zeros and not _vazio(r.valor):
        texto = _como_texto(r.valor)
        if texto.isdigit() and len(texto) < v.completar_zeros:
            r.valor = texto.zfill(v.completar_zeros)
            r.ajustes.append(f"{v.cabecalho} {texto} completado para {r.valor}")
        elif texto.isdigit():
            r.valor = texto

    # 5b. Zeros à esquerda até o próximo comprimento aceito (EAN: 8, 13 ou 14)
    if v.completar_ate_padrao and v.regras.comprimentos and not _vazio(r.valor):
        texto = _como_texto(r.valor)
        alvo = next((n for n in sorted(v.regras.comprimentos) if n >= len(texto)), None)
        if texto.isdigit() and alvo and alvo > len(texto):
            r.valor = texto.zfill(alvo)
            r.ajustes.append(f"{v.cabecalho} {texto} completado com zeros para {r.valor}")

    # 6. Casas decimais fixas
    if v.casas_fixas is not None and not _vazio(r.valor):
        try:
            num = r.valor if isinstance(r.valor, Decimal) else Decimal(_como_texto(r.valor).replace(",", "."))
            arredondado = num.quantize(Decimal(1).scaleb(-v.casas_fixas), rounding=ROUND_HALF_UP)
            if arredondado != num:
                r.ajustes.append(f"{v.cabecalho} {num} arredondado para {arredondado}")
            r.valor = arredondado
        except InvalidOperation:
            pass  # a validação abaixo acusa "não é um número"

    # 7. Validação
    r.problemas += validar_valor(v, r.valor)
    return r


def encontrar_csosn(valores: Iterable[Any]) -> dict[str, int]:
    """CSOSNs presentes nos dados de origem, com a quantidade de cada um."""
    contagem = Counter(_como_texto(v) for v in valores if not _vazio(v))
    return {codigo: n for codigo, n in sorted(contagem.items()) if codigo in CSOSN}
