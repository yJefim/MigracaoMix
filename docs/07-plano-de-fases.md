# 07 — Plano de fases

Cada fase termina com: entregas, arquivos criados ou alterados, testes executados,
limitações e **pausa para validação** antes da próxima. O relatório de cada fase fica em
`docs/fases/`.

| Fase | Tema | Status |
|---|---|---|
| 1 | Estrutura inicial e interface | Entregue e aprovada |
| 2 | Agente local e conexão real com Firebird 2.5 | Entregue |
| 3 | Exploração de tabelas e campos | Entregue |
| 4 | Importação e leitura do template Excel | Entregue (biblioteca com 4 templates) |
| 5 | Mapeamento de campos e relacionamentos | Entregue (SysPDV com mapeamento padrão) |
| 6 | Extração dos dados e geração da planilha | **Entregue — aguardando teste no SysPDV** |
| 7 | Limpeza de sessões, segurança e testes | Pendente |
| 8 | Publicação e acesso remoto | Pendente |

## Fase 1 — Estrutura inicial e interface
- Monorepo; agente FastAPI mínimo (`/health`, pareamento, sessões em memória com pasta
  temporária e TTL); frontend React com as 7 telas em fluxo de assistente.
- Pareamento por token, CORS restrito, escuta só em `127.0.0.1`.
- Logging com redação de senhas e tokens ativo desde o início.
- **Aceite:** a interface abre, pareia com o agente e mostra o status. Nenhuma tela usa
  dados simulados: etapas ainda não implementadas informam que não estão disponíveis.

## Fase 2 — Agente local e conexão real com Firebird 2.5
- Seleção do `.FDB` por diálogo nativo; credenciais; charset; testar; status;
  desconectar e trocar de banco.
- Detecção de ODS, arquivo em uso, quatro camadas de somente leitura.
  (Conferência por hash retirada na Fase 3 — ver `fases/fase-3.md`.)
- Empacotamento inicial (Windows) com cliente Firebird.
- **Aceite:** conecta em banco real; hash do arquivo idêntico antes e depois.

## Fase 3 — Exploração de tabelas e campos
- Metadados: tabelas, views, colunas, tipos, PKs, FKs.
- Explorador com busca, tipos legíveis, amostra limitada de registros.
- **Aceite:** estrutura confere com IBExpert/FlameRobin no mesmo banco.

## Fase 4 — Importação e leitura do template Excel
- Upload, cópia isolada, hash, inventário, detecção de cabeçalhos com confirmação,
  escolha de aba, relatório de recursos não preserváveis.
- **Aceite:** abas e colunas corretas nos templates reais; original intacto.

## Fase 5 — Mapeamento de campos e relacionamentos
- Seleção de colunas a preencher; associação a tabela/campo, valor fixo ou vazio.
- Tabela principal; relacionamentos sugeridos e manuais; regras para 1:N.
- Transformações por conjunto fechado de funções seguras (tipos, nulos, datas, números).
- Validação (obrigatórios, tipos, joins que multiplicam linhas); prévia transformada.
- Perfis de mapeamento reutilizáveis, sem credenciais nem dados.
- **Aceite:** prévia bate com consultas manuais conferidas.

## Fase 6 — Extração e geração da planilha
- Resumo antes de gerar; job com streaming, lotes, progresso e cancelamento.
- Geração na cópia, validação (reabrir, contagem, cabeçalhos intactos), download.
- **Aceite:** arquivo abre no Excel sem reparo, formatação preservada, contagens conferem.

## Fase 7 — Limpeza, segurança e testes
- Ciclo completo de sessão; limpeza por inatividade; varredura de órfãos na inicialização.
- Validação de uploads (tipo real, tamanho, ZIP bomb); testes de injeção no builder;
  isolamento entre sessões; auditoria de logs; testes de ponta a ponta e volume.
- **Aceite:** checklist de segurança aprovado; nenhum resíduo em disco após a sessão.

## Fase 8 — Publicação e acesso remoto
- Instalador assinado, inicialização opcional com o Windows, frontend publicado.
- Relay de saída para acesso remoto com autenticação forte e aprovação local.
- **Aceite:** uso completo a partir de outra máquina sem abrir portas no cliente.
