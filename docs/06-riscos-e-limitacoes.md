# 06 — Riscos técnicos e limitações

| # | Risco | Impacto | Mitigação |
|---|---|---|---|
| 1 | Leitura no FB 2.5 pode gravar no arquivo (coleta de lixo, sweep, triggers) | Alto — viola a regra absoluta | `no_gc`, `no_db_triggers`, cópia de trabalho, conferência de hash |
| 2 | `.FDB` aberto por servidor/ERP em uso | Médio | Detectar bloqueio, conectar via servidor, orientar o usuário |
| 3 | Arquivo de Firebird 3+ (ODS 12+) | Médio | Ler cabeçalho antes; driver plugável no futuro |
| 4 | Charset `NONE` ou acentuação errada | Alto em bases brasileiras | Charset configurável, amostra, decodificação com fallback |
| 5 | Arquitetura de bits: Python e `fbclient` precisam ser iguais | Alto — conexão falha | Agente 64 bits empacotado com `fbclient`/`fbembed` 64 bits |
| 6 | Firebird 2.5 fora de suporte oficial | Baixo agora, médio no futuro | Interface de driver isolada |
| 7 | Navegadores bloqueando o site hospedado de acessar o agente local | Alto no modo hospedado | Interface servida pelo próprio agente como caminho principal |
| 8 | openpyxl descarta imagens, gráficos, macros, validações avançadas | Médio | Inventário com aviso; plano B por injeção de XML |
| 9 | Volume: openpyxl consome muita memória; limite de 1.048.576 linhas | Médio | Streaming com `fetchmany`, aviso de limite, plano B |
| 10 | Bancos legados sem chaves estrangeiras declaradas | Médio | Sugestões por nome só como hipótese, com confirmação manual |
| 11 | Joins 1:N duplicando registros | Alto — dados errados | Tabela principal define a granularidade; comparação de contagens; regras para 1:N |
| 12 | `COUNT(*)` lento em tabelas grandes | Baixo | Contagem opcional, com tempo limite e cancelamento |
| 13 | Testes exigem bancos e templates reais | Médio | Amostras reais ou anonimizadas; dados fictícios só em testes automatizados, nunca no produto |
| 14 | Toda conexão atualiza contadores de transação no cabeçalho do `.FDB` (comportamento do Firebird) | Baixo — nenhum dado muda, mas a data do arquivo muda | Documentado; para garantia byte a byte, cópia de trabalho |
