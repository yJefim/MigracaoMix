# 02 — Estrutura de pastas

```
MigracaoMix/
├── frontend/                      # React + Vite + TypeScript
│   ├── src/
│   │   ├── app/                   # rotas, layout, providers
│   │   ├── pages/                 # Dashboard, Conexao, Explorador, Template,
│   │   │                          # Mapeamento, Processamento, Resultado
│   │   ├── components/            # componentes reutilizáveis
│   │   ├── features/              # lógica por domínio (connection, schema, template,
│   │   │                          # mapping, jobs, session)
│   │   ├── api/                   # cliente HTTP tipado + pareamento com o agente
│   │   ├── store/                 # estado do assistente (sessão atual)
│   │   └── types/                 # tipos (futuramente gerados do OpenAPI)
│   └── tests/
│
├── agent/                         # Python + FastAPI (backend local)
│   ├── app/
│   │   ├── main.py                # bootstrap, CORS, middlewares
│   │   ├── api/routes/            # sessions, connection, schema, template,
│   │   │                          # mapping, preview, jobs, files
│   │   ├── core/                  # config, logging com redação, erros, segurança
│   │   ├── firebird/              # conexão read-only, metadados, query builder,
│   │   │                          # sql_guard, detecção de ODS            (Fase 2–3)
│   │   ├── excel/                 # inspector, storage, biblioteca, writer (Fase 4, 6)
│   │   ├── modelos/               # biblioteca: 4 templates + catalogo.json
│   │   ├── perfis/                # variáveis de cada template (JSON) + transformações
│   │   ├── mapping/               # modelo, consulta, sugestões, prévia, salvos (Fase 5)
│   │   ├── extraction/            # lotes, contagens, inconsistências     (Fase 6)
│   │   ├── sessions/              # ciclo de vida, pasta temp, TTL, limpeza
│   │   └── profiles/              # mapeamentos reutilizáveis             (Fase 5)
│   ├── tests/
│   ├── vendor/firebird/           # fbclient/fbembed 2.5 redistribuídos   (Fase 2)
│   └── packaging/                 # PyInstaller, instalador Windows       (Fase 2, 8)
│
├── docs/                          # este planejamento e relatórios de fase
└── scripts/                       # build, geração de tipos, utilitários
```

Pastas marcadas com fase são criadas quando a fase começa, para não manter código vazio
no repositório.

## Regras de separação

- `api/routes` só traduz HTTP ↔ serviços. Nenhuma regra de negócio nas rotas.
- `firebird/` é o único módulo que fala com o banco.
- `excel/` é o único módulo que abre arquivos `.xlsx`.
- `sessions/` é dono das pastas temporárias; os outros módulos pedem caminhos a ele.
- O frontend nunca monta SQL; envia apenas a descrição do mapeamento.
