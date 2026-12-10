# 03 — Tecnologias e dependências

## Agente (Python 3.11+)

| Uso | Biblioteca | Fase |
|---|---|---|
| API | `fastapi`, `uvicorn` (sem extras), `pydantic` v2, `pydantic-settings` | 1 |
| Upload de arquivos | `python-multipart` | 4 |
| Firebird 2.5 | `fdb` + cliente nativo Firebird 2.5 (`fbclient` / `fbembed`) | 2 |
| Excel | `openpyxl` + `defusedxml` (leitura segura de XML) | 4 |
| Tratamento pontual | `pandas` (opcional, só onde agregar valor) | 5–6 |
| Empacotamento | `pyinstaller` | 2, 8 |
| Testes | `pytest`, `httpx` | 1 |

### Sobre o driver Firebird

- `fdb` é o driver Python legado, voltado ao Firebird 2.x — por isso é a escolha para 2.5.
- `firebird-driver` é o driver novo, feito para Firebird 3+. Entra depois, atrás da
  interface de driver (ver `01-arquitetura.md`).
- **O Python do agente e o `fbclient` precisam ter a mesma arquitetura** (ambos 64 bits).

## Frontend

| Uso | Biblioteca |
|---|---|
| Base | React + Vite + TypeScript |
| Rotas | React Router |
| Dados da API | TanStack Query |
| Estado do assistente | Zustand |
| UI | Mantine |
| Tabelas grandes | TanStack Table + virtualização (Fase 3) |
| Editor de relacionamentos | React Flow (opcional, Fase 5) |
| Tipos | gerados do OpenAPI do FastAPI (a partir da Fase 2) |
