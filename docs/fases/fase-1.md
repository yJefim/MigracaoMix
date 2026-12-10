# Fase 1 — Estrutura inicial e interface

**Status:** entregue, aguardando validação.

## O que foi desenvolvido

### Agente local (`agent/`)
- Aplicação FastAPI com fábrica `create_app()` e entrada `python -m app`.
- **Escuta só em `127.0.0.1`**: a configuração rejeita qualquer outro endereço.
- **Pareamento**: código de 8 caracteres (sem caracteres ambíguos) exibido no console;
  troca após uso e após 5 tentativas erradas; token com validade de 12 h; comparação em
  tempo constante; endpoint para desparear.
- **CORS restrito** às origens configuradas, bloqueio de `Origin` não autorizada e
  suporte a Private Network Access (página hospedada acessando o agente local).
- **Sessões de importação**: uma ativa por vez; nova importação encerra e limpa a
  anterior; pasta temporária própria; ganchos de finalização para as próximas fases
  (fechar conexão Firebird, apagar arquivos); expiração por inatividade; varredura de
  pastas órfãs ao iniciar; limpeza ao encerrar o agente.
- **Logs com redação** de senhas, tokens, códigos e cabeçalho `Authorization`.
- **Capacidades por etapa** (`/api/status`): informa à interface quais etapas existem e
  em que fase cada uma será entregue.
- Serve o build do frontend (modo principal de acesso).

### Interface (`frontend/`)
- React + Vite + TypeScript + Mantine + TanStack Query + Zustand + React Router.
- Tela de pareamento com detecção do agente (tenta de novo a cada 5 s).
- Layout com menu lateral das 7 telas: Dashboard, Conexão, Explorador, Template,
  Mapeamento, Processamento e Resultado. Responsivo (menu recolhível no celular).
- Dashboard com operação atual, "Nova importação", "Encerrar e limpar" e quadro das
  etapas disponíveis.
- Telas das etapas futuras **sem dados simulados**: informam a fase de entrega e o que
  farão.
- Token mantido só em memória; resposta 401 devolve à tela de pareamento.

## Endpoints

| Método | Rota | Autenticação | Descrição |
|---|---|---|---|
| GET | `/api/health` | pública | Agente no ar e versão |
| POST | `/api/pair` | pública | Troca código por token |
| POST | `/api/unpair` | token | Revoga o token |
| GET | `/api/status` | token | Versão e capacidades |
| POST | `/api/sessions` | token | Nova importação |
| GET | `/api/sessions/current` | token | Sessão atual |
| DELETE | `/api/sessions/{id}` | token | Encerra e limpa |

## Testes executados

- **Agente:** 19 testes `pytest` — saúde, pareamento (uso único, troca após tentativas,
  formato com hífen), revogação, bloqueio de origem, CORS + Private Network, recusa de
  host não local, ciclo de sessão, finalizadores, expiração, varredura de órfãos,
  redação de logs.
- **Interface:** 4 testes `vitest` — normalização do código, envio do token, descarte do
  token em 401, mensagem com agente fora do ar. Build de produção sem erros de tipo.
- **Ponta a ponta:** agente servindo o build, pareamento, nova importação, navegação
  entre telas e encerramento do agente (pasta da sessão removida). Sem erros no console
  do navegador.

## Limitações conhecidas

- Recarregar a página exige parear de novo (token só em memória, por segurança).
- O agente ainda não é um executável instalável (empacotamento começa na Fase 2).
- Modo hospedado não testado em navegadores reais contra um domínio público
  (Fase 8).
- Tipos do frontend escritos à mão; passam a ser gerados do OpenAPI na Fase 2.

## Próxima fase

Fase 2 — conexão real com Firebird 2.5. Precisa de um arquivo `.FDB` real (ou
anonimizado) para os testes de aceite.
