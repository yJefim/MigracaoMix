"""Processamento: verificar os dados e gerar a planilha, em segundo plano.

Modos:
- ``analisar``: lê do banco, aplica as regras e monta o relatório de inconsistências,
  sem gravar nada;
- ``gerar``: faz o mesmo e grava a planilha numa cópia do template; depois confere o
  arquivo gerado e se o template original continua intacto.

O banco é lido em lotes; só as colunas mapeadas e as linhas da tabela principal (com
filtros) são trazidas. A numeração automática do código precisa conhecer todos os
códigos existentes antes de numerar, por isso as linhas lidas ficam em memória durante
o processamento (só as colunas mapeadas).
"""

from __future__ import annotations

import logging
import re
import threading
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from app.excel.biblioteca import carregar_biblioteca
from app.excel.service import TemplateState
from app.excel.writer import conferir, gravar
from app.firebird.driver import ReadOnlyConnection
from app.firebird.metadata import Schema
from app.firebird.values import to_display
from app.mapping import consulta as consulta_mod
from app.mapping.modelo import Mapeamento, validar_estrutura
from app.mapping.servico import _indice_coluna, _valor_origem, diagnosticar_multiplicacao, mensagem_multiplicacao
from app.perfis.modelo import Variavel
from app.perfis.transformacao import Contexto, Sequencia, aplicar

log = logging.getLogger(__name__)
LOTE = 1000
MAX_EXEMPLOS = 5


class Estado(str, Enum):
    NA_FILA = "na_fila"
    LENDO = "lendo"
    TRANSFORMANDO = "transformando"
    GRAVANDO = "gravando"
    CONFERINDO = "conferindo"
    CONCLUIDO = "concluido"
    CANCELADO = "cancelado"
    ERRO = "erro"


ETAPAS = {
    Estado.NA_FILA: "Preparando",
    Estado.LENDO: "Lendo os dados do banco",
    Estado.TRANSFORMANDO: "Aplicando as regras do template",
    Estado.GRAVANDO: "Gravando a planilha",
    Estado.CONFERINDO: "Conferindo o arquivo gerado",
    Estado.CONCLUIDO: "Concluído",
    Estado.CANCELADO: "Cancelado",
    Estado.ERRO: "Erro",
}


class Cancelado(Exception):
    pass


def nome_arquivo(template: TemplateState) -> str:
    """Nome da planilha gerada.

    Template da biblioteca → nome fixo do catálogo (``TEMPLATE MERCADORIAS.XLSX``).
    Template enviado → ``TEMPLATE <NOME DO ARQUIVO ENVIADO>.XLSX``.
    """
    if template.library_id:
        modelo = carregar_biblioteca().get(template.library_id)
        if modelo and modelo.arquivo_saida:
            return modelo.arquivo_saida
    base = Path(template.stored.file_name or "").stem
    base = re.sub(r"[^\w -]+", " ", base, flags=re.UNICODE).strip().upper()
    base = re.sub(r"^TEMPLATE\s*", "", base).strip() or "MIGRACAO"
    return f"TEMPLATE {base}.XLSX"


@dataclass
class Processamento:
    modo: str  # "analisar" | "gerar"
    pular_linhas_com_erro: bool = False
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    estado: Estado = Estado.NA_FILA
    total: int = 0
    processados: int = 0
    iniciado_em: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    concluido_em: datetime | None = None
    erro: str | None = None
    resumo: dict | None = None
    resultado: dict | None = None
    arquivo: Path | None = None
    _cancelar: threading.Event = field(default_factory=threading.Event, repr=False)
    _thread: threading.Thread | None = field(default=None, repr=False)

    @property
    def ativo(self) -> bool:
        return self.estado not in (Estado.CONCLUIDO, Estado.CANCELADO, Estado.ERRO)

    def cancelar(self) -> None:
        self._cancelar.set()

    def aguardar(self, timeout: float | None = None) -> None:
        if self._thread:
            self._thread.join(timeout)

    def _checar(self) -> None:
        if self._cancelar.is_set():
            raise Cancelado

    def progresso(self) -> float:
        if self.estado in (Estado.CONCLUIDO,):
            return 1.0
        if not self.total:
            return 0.0
        # leitura e transformação contam metade cada; gravação usa a mesma contagem
        return min(1.0, self.processados / self.total)

    def public(self) -> dict:
        return {
            "id": self.id,
            "modo": self.modo,
            "pular_linhas_com_erro": self.pular_linhas_com_erro,
            "estado": self.estado.value,
            "etapa": ETAPAS[self.estado],
            "progresso": round(self.progresso(), 4),
            "total": self.total,
            "processados": self.processados,
            "iniciado_em": self.iniciado_em.isoformat(),
            "concluido_em": self.concluido_em.isoformat() if self.concluido_em else None,
            "erro": self.erro,
            "resumo": self.resumo,
            "resultado": self.resultado,
        }

    # ------------------------------------------------------------------ execução
    def iniciar(self, **kwargs) -> None:
        self._thread = threading.Thread(target=self._executar, kwargs=kwargs, daemon=True, name=f"proc-{self.id}")
        self._thread.start()

    def _executar(self, **kwargs) -> None:
        inicio = time.perf_counter()
        try:
            self._rodar(**kwargs)
            self.estado = Estado.CONCLUIDO
        except Cancelado:
            self.estado = Estado.CANCELADO
            if self.arquivo:
                self.arquivo.unlink(missing_ok=True)
        except Exception as exc:  # noqa: BLE001
            log.exception("Falha no processamento %s", self.id)
            self.erro = str(exc) or "Falha inesperada no processamento."
            self.estado = Estado.ERRO
            if self.arquivo:
                self.arquivo.unlink(missing_ok=True)
        finally:
            self.concluido_em = datetime.now(timezone.utc)
            if self.resumo is not None:
                self.resumo["tempo_ms"] = round((time.perf_counter() - inicio) * 1000)

    def _rodar(
        self,
        conn: ReadOnlyConnection,
        schema: Schema,
        mapeamento: Mapeamento,
        variaveis: list[Variavel],
        template: TemplateState,
        pasta_saida: Path,
        banco: str,
    ) -> None:
        if not template.stored.verify_original():
            raise RuntimeError("O template original foi alterado; carregue o template de novo.")
        problemas = [p for p in validar_estrutura(schema, mapeamento, variaveis) if p.nivel == "erro"]
        if problemas:
            raise RuntimeError("Mapeamento com pendências: " + "; ".join(p.mensagem for p in problemas))

        cons = consulta_mod.montar(schema, mapeamento)
        variaveis = sorted(variaveis, key=lambda v: _indice_coluna(v.coluna))

        # 1. Leitura — antes de tudo, nenhum registro pode sair repetido por relacionamento
        self.estado = Estado.LENDO
        if cons.duplicados:
            _, r = conn.select(cons.duplicados, cons.parametros_contagem)
            if int(r[0][0]):
                diag = diagnosticar_multiplicacao(conn, schema, mapeamento)
                raise RuntimeError(mensagem_multiplicacao(mapeamento, diag, int(r[0][0])))
        _, r = conn.select(cons.contagem, cons.parametros_contagem)
        self.total = int(r[0][0])
        brutas: list[tuple] = []
        for lote in conn.iter_select(cons.select, cons.parametros, batch_size=LOTE):
            self._checar()
            brutas.extend(lote)
            self.processados = len(brutas)
        self.total = len(brutas)

        # 2. Transformação
        self.estado = Estado.TRANSFORMANDO
        self.processados = 0
        codigo = next((v for v in variaveis if v.chave == "codigo"), None)
        usados = [_valor_origem(mapeamento, codigo, b, cons) for b in brutas] if codigo else []
        ctx = Contexto(
            sequencias={"codigo": Sequencia(usados=usados)},
            csosn_para_cst=dict(mapeamento.csosn_para_cst),
            envio=dict(mapeamento.envio),
        )
        preenchidas = {
            v.chave
            for v in variaveis
            if ((o := mapeamento.campos.get(v.chave)) and o.tipo in ("campo", "fixo")) or v.padrao or v.gerar_sequencia
        }

        por_var: dict[str, dict] = {
            v.chave: {"erros": 0, "avisos": 0, "ajustes": 0, "exemplos": []} for v in variaveis
        }
        linhas: list[dict[str, Any]] = []
        com_erro: set[int] = set()
        com_aviso: set[int] = set()
        linha_inicio = template.sheet.layout.data_start_row

        for i, bruta in enumerate(brutas):
            if i % LOTE == 0:
                self._checar()
            valores: dict[str, Any] = {}
            for v in variaveis:
                res = aplicar(v, _valor_origem(mapeamento, v, bruta, cons), ctx)
                valores[v.chave] = res.valor
                info = por_var[v.chave]
                erros = [p.mensagem for p in res.problemas if p.nivel == "erro"]
                avisos = [p.mensagem for p in res.problemas if p.nivel == "aviso"]
                if erros:
                    info["erros"] += 1
                    com_erro.add(i)
                if avisos:
                    info["avisos"] += 1
                    com_aviso.add(i)
                if res.ajustes:
                    info["ajustes"] += 1
                if (erros or avisos) and len(info["exemplos"]) < MAX_EXEMPLOS:
                    info["exemplos"].append(
                        {"linha": linha_inicio + i, "registro": _identificar(valores, bruta, cons), "mensagem": (erros or avisos)[0]}
                    )
            linhas.append(valores)
            self.processados = i + 1

        duplicados = _duplicados(variaveis, linhas, por_var, com_erro, linha_inicio)

        self.resumo = {
            "linhas": len(linhas),
            "linhas_com_erro": len(com_erro),
            "linhas_com_aviso": len(com_aviso - com_erro),
            "duplicados": duplicados,
            "colunas_preenchidas": len(preenchidas),
            "colunas_template": len(variaveis),
            "por_variavel": [
                {"chave": v.chave, "coluna": v.coluna, "cabecalho": v.cabecalho, "preenchida": v.chave in preenchidas,
                 **por_var[v.chave]}
                for v in variaveis
            ],
        }
        if self.modo == "analisar":
            return

        # 3. Gravação
        self.estado = Estado.GRAVANDO
        a_gravar = [l for i, l in enumerate(linhas) if not (self.pular_linhas_com_erro and i in com_erro)]
        self.total, self.processados = len(a_gravar), 0
        # Pasta própria por geração: o nome é sempre o mesmo e nada é sobrescrito.
        destino = pasta_saida / self.id
        destino.mkdir(parents=True, exist_ok=True)
        self.arquivo = destino / nome_arquivo(template)

        def progresso(n: int) -> None:
            self.processados = n
            if n % LOTE == 0:
                self._checar()

        g = gravar(
            template.stored.working,
            self.arquivo,
            template.sheet.name,
            linha_inicio,
            variaveis,
            a_gravar,
            ao_gravar=progresso,
        )

        # 4. Conferência
        self.estado = Estado.CONFERINDO
        problemas_conf = conferir(
            self.arquivo, template.stored.working, template.sheet.name,
            template.sheet.layout.header_row, linha_inicio, g.linhas,
        )
        self.resultado = {
            "arquivo": self.arquivo.name,
            "tamanho": self.arquivo.stat().st_size,
            "linhas_gravadas": g.linhas,
            "linhas_puladas": len(linhas) - len(a_gravar),
            "primeira_linha": g.primeira_linha,
            "ultima_linha": g.ultima_linha,
            "celulas": g.celulas,
            "conferencia_ok": not problemas_conf,
            "problemas_conferencia": problemas_conf,
            "original_intacto": template.stored.verify_original(),
        }


def _identificar(valores: dict, bruta: tuple, cons) -> str:
    cod = valores.get("codigo")
    desc = valores.get("descricao")
    if cod or desc:
        return " — ".join(str(x) for x in (cod, desc) if x)
    return ", ".join(str(to_display(k)) for k in bruta[len(cons.colunas):]) or "?"


def _duplicados(variaveis, linhas, por_var, com_erro, linha_inicio) -> list[dict]:
    """Variáveis que não podem repetir (código, cód. adicional): valores repetidos viram erro."""
    resultado = []
    for v in variaveis:
        if not v.regras.unico:
            continue
        onde: dict[str, list[int]] = defaultdict(list)
        for i, l in enumerate(linhas):
            valor = l.get(v.chave)
            if valor in (None, ""):
                continue
            partes = str(valor).split(v.regras.separador) if v.regras.separador else [str(valor)]
            for p in {x.strip() for x in partes if x.strip()}:
                onde[p].append(i)
        repetidos = {k: idx for k, idx in onde.items() if len(idx) > 1}
        if not repetidos:
            continue
        info = por_var[v.chave]
        for valor, idx in repetidos.items():
            for i in idx:
                if i not in com_erro:
                    info["erros"] += 1
                com_erro.add(i)
            if len(info["exemplos"]) < MAX_EXEMPLOS:
                linhas_txt = ", ".join(str(linha_inicio + i) for i in idx[:5])
                info["exemplos"].append(
                    {"linha": linha_inicio + idx[0], "registro": valor,
                     "mensagem": f"{v.cabecalho}: '{valor}' se repete nas linhas {linhas_txt}."}
                )
        resultado.append({"chave": v.chave, "cabecalho": v.cabecalho, "valores_repetidos": len(repetidos),
                          "linhas": sum(len(i) for i in repetidos.values())})
    return resultado

