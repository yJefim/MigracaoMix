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
| GRUPO | chave primária do GRUPO (ex.: `SECCOD` + `GRPCOD`) | todos |
| SUBGRUPO | chave primária do SUBGRUPO (ex.: `SECCOD` + `GRPCOD` + `SGRCOD`) | todos |
| TRIBUTACAO | chave primária da TRIBUTACAO, pelo nome igual no PRODUTO | todos |
| IMPOSTOS_FEDERAIS_PRODUTOS | `PROCOD` | todos |
| IMPOSTOS_FEDERAIS | chave primária, via IMPOSTOS_FEDERAIS_PRODUTOS | todos |

As ligações são montadas a partir da **chave primária real** de cada tabela no banco:
cada coluna da chave que existe com o mesmo nome numa tabela já incluída vira
condição. Assim, se GRUPO tiver chave composta (seção + grupo), a ligação usa as duas
colunas e não mistura grupos de seções diferentes. Se alguma tabela não puder ser
ligada, o relatório do mapeamento mostra qual e ela pode ser ligada em
"Relacionamentos".

Se ESTOQUE ou IMPOSTOS_FEDERAIS_PRODUTOS tiverem mais de um registro por produto
(ex.: estoque por loja), a validação acusa "registros multiplicados" — acrescente uma
condição fixa (ex.: loja 1) ou mude para "só o primeiro".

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

Ainda **não testado no SysPDV real**: os nomes das colunas de ligação da TRIBUTACAO e
dos IMPOSTOS_FEDERAIS são descobertos pela chave primária de cada tabela no banco.
