# Fase 6 — Extração dos dados e geração da planilha

**Status:** entregue; aguardando teste com o SysPDV real.

## Fluxo

Etapas no menu: Conexão → Template → Mapeamento → **Processamento** → **Resultado**.
Cada tela termina com um botão para a próxima (Próximo: template / mapeamento /
processamento).

### Processamento
1. **Resumo** do que será migrado: sistema, banco, template, tabela principal, campos
   mapeados, estoque (enviado ou não) e conversão CSOSN → CST.
2. **Verificar dados** — lê todos os registros, aplica as regras e mostra:
   linhas, linhas com erro, linhas só com aviso, colunas preenchidas; inconsistências
   **por coluna** com até 5 exemplos (linha da planilha, código e descrição do produto,
   motivo); valores repetidos em campos que não podem repetir (código, Cód. Adicional);
   quantos valores cada regra ajustou. Nada é gravado.
3. **Gerar planilha** — opção "Não incluir as linhas com erro". Barra de progresso com
   etapa e contagem; **cancelar** a qualquer momento (o arquivo parcial é apagado).

### Resultado
- Nome fixo por template (D51): `TEMPLATE MERCADORIAS.XLSX`, `TEMPLATE CLIENTES.XLSX`,
  `TEMPLATE CONTAS A PAGAR.XLSX`, `TEMPLATE CONTAS A RECEBER.XLSX`. Cada geração fica
  numa pasta própria da sessão, então nada é sobrescrito.
- Linhas gravadas, linhas não incluídas, células preenchidas, tempo.
- Selos **arquivo conferido** e **template original intacto**.
- **Baixar planilha** (vai para a pasta de downloads do navegador).
- **Concluir e limpar** (fecha a conexão e apaga os temporários da importação, inclusive
  a planilha — baixe antes) ou **Nova importação**.

## Como a planilha é gravada (`agent/app/excel/writer.py`)

- A partir da **cópia de trabalho** do template; o original nunca é aberto para escrita e
  o arquivo gerado nunca pode ter o mesmo caminho da cópia.
- Grava a partir da linha de início (linha 3 em Mercadorias), só nas colunas das
  variáveis; a coluna A e a instrução "Inserir a partir desta linha…" ficam como estão.
- **Célula sem valor não é gravada** — fica exatamente como no template.
- Cada célula nova recebe o **estilo da coluna do template** (o openpyxl não aplica
  sozinho): texto `@` nas colunas de código, `0.00` em preço, custo e estoque.
- Textos (código, EAN, NCM, CST…) como texto, preservando zeros à esquerda; números como
  número (preço/custo/estoque com 2 casas → o Excel em português mostra 12,90).
- A lista "Principal, Variação" (AW) é **estendida** até a última linha gravada.
- O Excel recalcula fórmulas ao abrir.
- **Conferência**: reabre o arquivo, compara abas e cabeçalhos com o template e confere a
  quantidade de linhas; confere também o SHA-256 do template original.

## Processamento (`agent/app/extraction/processamento.py`)

Roda em segundo plano: leitura em lotes de 1.000 (só colunas mapeadas e linhas da
tabela principal com filtros) → transformação (mesmo motor da prévia) → verificação de
repetidos → gravação → conferência. A numeração automática do código precisa conhecer
todos os códigos antes de numerar, por isso as linhas lidas ficam em memória durante o
processamento. Gerar de novo apaga a planilha anterior da importação.

Rotas: `POST /api/processing` (`modo`: `analisar` | `gerar`, `pular_linhas_com_erro`),
`GET /api/processing`, `POST /api/processing/cancelar`, `GET /api/processing/arquivo`.

## Testes executados

- **Agente: 284 testes** (1 pulado: banco real). Novos:
  - Gravação no template real de Mercadorias: linha 3, cabeçalho e instrução intactos,
    original com o mesmo SHA-256, códigos como texto, preço/custo/estoque `0.00`,
    inteiro como inteiro, vazios não gravados, lista estendida para 1.200 linhas
    (`AW3:AW1202`), estilo da coluna aplicado, recusa de sobrescrever o template,
    conferência detectando cabeçalho alterado.
  - Processamento com banco estilo SysPDV: verificar sem gravar (2 linhas com erro no
    CST, com exemplos), gerar e baixar (valores conferidos célula a célula no arquivo
    baixado), pular linhas com erro, estoque desligado, valores repetidos em campo
    único, mapeamento com pendência, nova geração apaga a anterior, nova importação limpa
    tudo, nome do arquivo.
- **Interface: 16 testes** e build sem erros.
- **Ponta a ponta no navegador** até o download; o arquivo baixado foi aberto e
  conferido. Sem erros no console.

## Limitações

- Ainda não testado com o SysPDV real.
- Mercadorias com grade (linhas Principal/Variação) ainda saem com uma linha por produto.
- As linhas lidas ficam em memória durante o processamento (só colunas mapeadas): para
  dezenas de milhares de produtos é tranquilo; para milhões de linhas seria preciso
  gravar em fluxo.

## Correção após o primeiro teste real (11/12/2026)

O SysPDV real gerou 31.076 linhas para 15.538 produtos: cada produto tem dois registros
em IMPOSTOS_FEDERAIS_PRODUTOS (PIS e COFINS). Correções:
- mapeamento padrão: as duas tabelas de impostos federais em "só o primeiro registro",
  em cadeia;
- validação: diz qual tabela repete registros e quantos por produto;
- processamento: recusa gerar enquanto houver repetição, com a mesma mensagem;
- tela: marcar "só o primeiro" numa tabela leva junto as tabelas ligadas a ela.
Testes: 286 no agente (caso PIS + COFINS no banco de teste) e 17 na interface.
