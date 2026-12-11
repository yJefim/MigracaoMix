# SysPDV

Primeiro sistema de origem com fluxo próprio (definido pelo usuário em 11/12/2026).

## Nova importação

**Nova importação** abre a escolha do sistema: **SysPDV**, GDoor (em breve),
EasyAssist (em breve) e **Outros** (qualquer Firebird, conexão e mapeamento manuais).

## Conexão

Só o arquivo `.FDB`. Usuário (`SYSDBA`), senha e charset ficam guardados no agente
(`agent/app/sistemas/catalogo.json`) e nunca vão para a interface nem para os logs.

**Charset:** o padrão do próprio banco. Como o Firebird não grava o charset no
cabeçalho do arquivo, o agente abre uma primeira conexão para lê-lo e reconecta com
ele. Bancos com charset `NONE` usam `WIN1252`, o padrão dos sistemas brasileiros.

As opções avançadas (servidor) continuam disponíveis.

## Mapeamento padrão: SysPDV → Mercadorias

Arquivo: `agent/app/sistemas/syspdv_mercadorias.json`. Aplicado automaticamente ao
abrir o Mapeamento (botão **Reaplicar mapeamento padrão** para refazer). A tela mostra
só as tabelas do SysPDV usadas; "Mostrar todas as tabelas do banco" libera o restante.

### Tabelas e ligações

| Tabela | Ligação com o produto | Modo |
|---|---|---|
| PRODUTO | principal (1 linha por produto) | — |
| PRODUTOAUX | `PROCOD` | **só o primeiro** registro (vários códigos de barras por produto) |
| ESTOQUE | `PROCOD` | todos |
| SECAO | `SECCOD` | todos |
| GRUPO | `GRPCOD` (ou `SECCOD` + `GRPCOD`, se a chave primária do GRUPO for composta) | todos |
| SUBGRUPO | `SGRCOD` (ou a chave composta completa do SUBGRUPO) | todos |
| TRIBUTACAO | `TRBID` (confirmado) | todos |
| IMPOSTOS_FEDERAIS_PRODUTOS (ou IMPOSTOS_FEDERAIS_PRODUTO) | `PROCOD` | **só o primeiro** (um registro por imposto: PIS e COFINS) |
| IMPOSTOS_FEDERAIS | chave primária, via IMPOSTOS_FEDERAIS_PRODUTOS (produto > impostos_federais_produtos < impostos_federais) | **só o primeiro** (em cadeia com a anterior) |

As colunas de ligação informadas (PROCOD, SECCOD, GRPCOD, SGRCOD, TRBID) garantem a
ligação. Quando a **chave primária real** da tabela contém essa coluna e outras que
também existem no produto (ex.: GRUPO com SECCOD + GRPCOD), a ligação usa a chave
completa e não mistura grupos de seções diferentes. IMPOSTOS_FEDERAIS se liga pela sua
chave primária à IMPOSTOS_FEDERAIS_PRODUTOS. Se alguma tabela não puder ser
ligada, o relatório do mapeamento mostra qual e ela pode ser ligada em
"Relacionamentos".

**Produtos duplicados (corrigido em 11/12/2026).** No primeiro teste com o banco real,
os 15.538 produtos saíram duas vezes (31.076 linhas): IMPOSTOS_FEDERAIS_PRODUTOS tem um
registro por imposto federal (PIS e COFINS) para cada produto. As duas tabelas de
impostos passaram para "só o primeiro registro", lidas em cadeia numa subconsulta.

Se outra tabela (ex.: ESTOQUE por loja) tiver mais de um registro por produto, a
validação mostra **qual** tabela e **quantos** registros por produto, e o processamento
não gera a planilha até isso ser resolvido (condição fixa, ex.: loja 1, ou "só o
primeiro").

### Campos

| Variável | Campo do SysPDV | Regra aplicada |
|---|---|---|
| código | PRODUTO.PROCOD | vazio → numeração |
| descrição | PRODUTO.PRODES | obrigatória |
| gtin/ean | PRODUTOAUX.PROCODAUX | primeiro código; 8/13/14 dígitos |
| embalagem | PRODUTO.PROUNID | vazio → UN |
| ncm | PRODUTO.PRONCM | zeros à esquerda até 8 |
| cest | PRODUTO.PROCEST | opcional |
| preço | PRODUTO.PROPRCVDAVAR | 2 casas |
| cst | TRIBUTACAO.TRBTABBCFE | CSOSN → CST pela tela de conversão |
| solicitar balança | PRODUTO.PROENVBAL | S → T, N → F; vazio → F |
| exportar p/ balança | PRODUTO.PROENVBAL | S → T, N → F; vazio → F |
| custo unitário | PRODUTO.PROPRCCST | 2 casas |
| estoque | ESTOQUE.ESTATU | envio opcional |
| seção | SECAO.SECDES | vazio → GERAL |
| grupo | GRUPO.GRPDES | opcional |
| subgrupo | SUBGRUPO.SGRDES | opcional |
| cst pis/cofins | IMPOSTOS_FEDERAIS.IMPFEDSTSAI | só se tiver |

Para incluir mais campos depois: acrescentar a tabela em `tabelas` e o campo em
`campos` no `syspdv_mercadorias.json`.

## Testado com

Banco de teste com as 9 tabelas (8 + PRODUTO) e uma tabela a mais que não deve ser
usada: produto com 2 códigos de barras, grupos com o mesmo código em seções
diferentes, produto sem seção/tributação/imposto federal, CSOSN 102, balança S/N,
banco com charset WIN1252 e banco com charset NONE.

Ainda **não testado no SysPDV real**. A ligação IMPOSTOS_FEDERAIS_PRODUTOS →
IMPOSTOS_FEDERAIS é descoberta pela chave primária da IMPOSTOS_FEDERAIS.
