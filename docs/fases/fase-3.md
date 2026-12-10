# Fase 3 — Exploração de tabelas e campos

**Status:** entregue; aguardando teste no banco real `SYSPDV_SRV.FDB`.

## Correção da Fase 2: verificação de integridade removida

Ao conferir o `SYSPDV_SRV.FDB` depois dos testes da Fase 2, a data de modificação do
arquivo tinha mudado. Lendo só o cabeçalho:

| Campo do cabeçalho | Antes | Depois |
|---|---|---|
| Próxima transação | 125.262.353 | 125.262.357 |
| Transação ativa mais antiga | 123.383.130 | 125.262.356 |

**Nenhum dado foi alterado.** O Firebird registra no cabeçalho e nas páginas de controle
de transações o número de cada transação e conexão — inclusive das somente leitura. Isso
acontece com qualquer ferramenta (IBExpert, FlameRobin, o próprio SysPDV) e não pode ser
desligado.

Consequência: a verificação por SHA-256 da Fase 2 **sempre** acusaria "alterado",
mesmo sem nenhuma alteração de dados. Um alarme que sempre dispara não protege nada,
então ela foi retirada (decisão D13 revista). A garantia continua sendo a das quatro
camadas: transação read-only, `no_gc`, `no_db_triggers` e `sql_guard`. Para uma
garantia byte a byte, o caminho é a cópia de trabalho (Fase 7, se necessária).

## O que foi desenvolvido

### Agente
| Arquivo | Função |
|---|---|
| `firebird/metadata.py` | Lê tabelas, views, colunas, tipos, chaves primárias (inclusive compostas), chaves únicas, chaves estrangeiras (com regras de UPDATE/DELETE), índices e descrições. Converte os códigos internos do Firebird em tipos legíveis (`NUMERIC(15,2)`, `VARCHAR(60) CHARACTER SET WIN1252`, `BLOB SUB_TYPE TEXT`…) e numa categoria (inteiro, decimal, texto, data…) que será usada nas conversões da Fase 5 |
| `firebird/query_builder.py` | Monta consultas só com nomes **encontrados nos metadados**, sempre entre aspas duplas; limita a amostra a 200 registros |
| `firebird/values.py` | Converte valores para exibição: decimais com as casas da coluna (1500.50), datas ISO, inteiros grandes como texto, binários como `<binário: n bytes>`, textos longos truncados |
| `firebird/driver.py` | Erros de consulta traduzidos (ex.: caractere que o charset não converte → sugestão de trocar o charset) |
| `api/routes/schema.py` | Rotas do explorador |

A estrutura é lida **uma vez por conexão** e guardada em memória; o botão "Atualizar
estrutura" relê. Tabelas de sistema (`RDB$…`) não aparecem e não podem ser consultadas.

Rotas: `GET /api/schema/relations`, `GET /api/schema/relations/{nome}`,
`GET …/{nome}/sample?limit=`, `GET …/{nome}/count`, `GET /api/schema/relationships`,
`GET/PUT /api/schema/selection`.

### Interface — tela Explorador
- Lista de tabelas e views com busca por nome **ou descrição**, sem diferenciar acentos e
  maiúsculas; filtros Todas / Tabelas / Views / Selecionadas; resumo por tabela (colunas,
  PK, FKs, quantas tabelas a referenciam).
- Detalhes em abas:
  - **Colunas:** posição, nome, tipo, nulo, domínio, descrição, ícones de PK/FK.
  - **Relacionamentos:** para onde a tabela aponta e quem aponta para ela; clicar no
    nome abre a outra tabela. Aviso de que só aparecem chaves **declaradas**.
  - **Índices:** colunas, único, descendente, inativo.
  - **Amostra:** 10/50/100/200 registros, contagem sob demanda, a consulta executada é
    mostrada, NULL destacado, dica de charset.
- **Seleção para o mapeamento:** caixas de seleção na lista e etiquetas no topo; a
  seleção fica na sessão e é descartada ao desconectar ou trocar de banco.

## Testes executados

- **Agente: 114 testes** (1 pulado: banco real).
  - Unitários: 16 combinações de tipos do Firebird, aspas em identificadores, nomes
    desconhecidos/injeção recusados, limite da amostra, conversões de exibição.
  - **Integração com Firebird real** (banco de teste com 5 tabelas, 1 view, PK composta,
    3 FKs incluindo `ON DELETE CASCADE`, índice, campo único, comentários, BLOB de texto e
    uma tabela chamada `"Tabela Mista"` com coluna `Outra "Aspas"`): listagem, tipos,
    chaves, índices, amostra com acentos e decimais, amostra de view, contagem de 2.500
    registros, tabelas de sistema e nomes maliciosos recusados, seleção descartada ao
    desconectar.
- **Interface: 9 testes** (filtro com acentos, seleção) e build sem erros.
- **Ponta a ponta no navegador:** conectar → explorar → abrir tabela → relacionamentos →
  navegar para outra tabela → amostra → contagem → busca → seleção. Sem erros no console.

## Limitações

- Ainda não testado contra o Firebird 2.5 real (ambiente de desenvolvimento tem o 3.0;
  as tabelas de sistema usadas são as mesmas).
- A contagem de registros não pode ser cancelada; em tabelas muito grandes pode demorar.
- Relacionamentos não declarados ainda não são sugeridos — isso entra na Fase 5, com
  confirmação manual obrigatória.

## Teste de aceite no seu computador

1. Rode `iniciar-agente.bat` (não precisa reinstalar).
2. Nova importação → Conexão → conecte o `SYSPDV_SRV.FDB` → **Explorar banco**.
3. Confira: quantidade de tabelas, uma tabela que você conhece (ex.: produtos ou
   clientes), os tipos das colunas e uma amostra — **especialmente a acentuação**.
4. Se os acentos aparecerem errados, desconecte e conecte com outro charset
   (WIN1252 primeiro).
5. Marque as tabelas que vão compor a planilha de migração.
