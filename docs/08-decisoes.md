# 08 — Decisões

## Decisões adotadas

| # | Decisão | Motivo |
|---|---|---|
| D1 | O backend FastAPI é o agente local | Dados nunca saem do computador do usuário |
| D2 | Nenhum endpoint aceita SQL livre | Regra absoluta de somente leitura |
| D3 | Quatro camadas de proteção de leitura + hash | Transação read-only sozinha não basta no FB 2.5 |
| D4 | Seleção de `.FDB` feita pelo agente | Navegador não fornece caminho real |
| D5 | Interface de driver Firebird | Futuras versões (3/4/5) |
| D6 | Template sempre em cópia, com hash | Original jamais alterado |
| D7 | Tabela principal define a granularidade | Evitar duplicação em joins 1:N |
| D8 | Data e hora no nome do arquivo gerado | Não sobrescrever gerações do mesmo dia |

## Decisões pendentes (premissas provisórias)

Enquanto não houver resposta, o desenvolvimento segue com as premissas abaixo.

| # | Pergunta | Premissa provisória |
|---|---|---|
| P1 | Sistema operacional dos usuários | Windows 64 bits |
| P2 | Bancos em uso por ERP/servidor ou arquivos avulsos? | Suportar os dois; cópia de trabalho quando o arquivo não estiver em uso |
| P3 | Volume típico por planilha | Até ~200 mil linhas com openpyxl; acima disso, avaliar plano B |
| P4 | Amostras reais (`.FDB` e templates) | Necessárias a partir da Fase 2 |
| P5 | Interface servida pelo agente como caminho principal | Sim; frontend hospedado como alternativa |
