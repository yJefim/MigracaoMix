# 01 — Arquitetura técnica

## Decisão central: o backend é o agente local

O backend FastAPI roda **no computador do usuário**, como um agente local instalado.
A conexão com o Firebird, as consultas SQL e a geração do Excel acontecem ali.
Na internet fica apenas o frontend (arquivos estáticos).

Consequência: os dados dos clientes **nunca passam por um servidor da Migração Mix**.
Isso atende às exigências de "não enviar o banco para a nuvem" e "não expor portas ou
credenciais do Firebird".

```
┌───────────────────────────────┐        HTTPS (estático)
│  Frontend React (hospedado)   │◄──────────────────────── CDN / hospedagem
│  roda no navegador do usuário │
└──────────────┬────────────────┘
               │ HTTP em 127.0.0.1:PORTA + token de pareamento
               ▼
┌────────────────────────────────────────────────────────────┐
│  AGENTE LOCAL (Python + FastAPI, executável instalado)      │
│  ├─ API REST (sessões, conexão, metadados, template, jobs)  │
│  ├─ Módulo Firebird  (fdb + fbclient/fbembed 2.5, leitura)  │
│  ├─ Módulo Excel     (openpyxl sobre cópia temporária)      │
│  ├─ Motor de mapeamento e extração (lotes, streaming)       │
│  ├─ Gerenciador de sessões (TTL, limpeza, isolamento)       │
│  └─ Pasta temporária por sessão                             │
└──────────────┬─────────────────────────────────────────────┘
               ▼
        Arquivo .FDB local (nunca modificado)
```

## Modos de acesso à interface

1. **Interface servida pelo agente** (caminho principal): o agente serve o build do
   frontend em `http://127.0.0.1:PORTA`. Funciona em qualquer navegador, sem depender
   das políticas de acesso a rede local.
2. **Frontend hospedado** (alternativa): a página na internet conversa com o agente em
   `127.0.0.1`. Navegadores restringem esse acesso (Chrome pede permissão e exige
   cabeçalhos específicos; Safari é mais restritivo). O agente envia os cabeçalhos
   necessários, mas este modo não é garantido em todos os navegadores.

## Princípios do agente

- Escuta **somente em `127.0.0.1`**, nunca em `0.0.0.0`.
- **Não existe endpoint que aceite SQL livre.** Todo SQL é gerado por um *query builder*
  interno, com identificadores validados contra os metadados lidos do banco, e passa por
  uma checagem final (`sql_guard`) que rejeita qualquer comando que não seja `SELECT`.
- Trabalho longo (extração, geração) roda como **job** com progresso e cancelamento.
- Credenciais ficam apenas em memória, descartadas ao desconectar, nunca em logs.
- Cada importação é uma **sessão isolada** com pasta temporária própria.

## Segurança da comunicação frontend ↔ agente

| Controle | Como |
|---|---|
| Pareamento | O agente gera um código ao iniciar (exibido no console). O usuário digita o código na interface e recebe um token de sessão. |
| Token | Enviado no cabeçalho `Authorization: Bearer`. Guardado só em memória no navegador. Comparação em tempo constante. |
| CORS | Liberado somente para origens configuradas (frontend oficial e desenvolvimento local). |
| Origem | Checagem do cabeçalho `Origin` nas requisições do navegador. |
| Rede local | Resposta ao *preflight* com `Access-Control-Allow-Private-Network: true` para origens permitidas. |
| Logs | Filtro de redação remove senhas, tokens e códigos de pareamento. |

## Acesso remoto (Fase 8)

O agente abre uma conexão **de saída** (WebSocket sobre TLS) para um relay na nuvem.
O usuário remoto fala com o relay, que encaminha comandos ao agente. Nenhuma porta é
aberta no computador do cliente. Para isso, a API é desenhada com comandos JSON
independentes do transporte (os mesmos serviços atendem HTTP local e o relay).

## Extensibilidade para outras versões do Firebird

O módulo `firebird/` expõe uma **interface de driver**. A primeira implementação usa `fdb`
(Firebird 2.5). Firebird 3/4/5 entram depois com `firebird-driver` como outra
implementação, sem alterar mapeamento, extração ou Excel.
