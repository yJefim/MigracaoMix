# Migração Mix

Aplicação web para extrair dados de bancos **Firebird** e preencher **templates Excel**
existentes, sem nunca alterar o banco de origem nem o arquivo modelo.

- **Agente local** (Python + FastAPI): roda no computador do usuário, conecta ao
  Firebird em modo somente leitura e gera as planilhas. Os dados não saem da máquina.
- **Interface** (React): servida pelo próprio agente ou hospedada na internet.

## Documentação

| Documento | Conteúdo |
|---|---|
| [00 — Especificação](docs/00-especificacao.md) | Requisitos originais do projeto |
| [01 — Arquitetura](docs/01-arquitetura.md) | Agente local, segurança, acesso remoto |
| [02 — Estrutura de pastas](docs/02-estrutura-de-pastas.md) | Organização do código |
| [03 — Tecnologias](docs/03-tecnologias-e-dependencias.md) | Bibliotecas e versões |
| [04 — Conexão Firebird](docs/04-conexao-firebird.md) | Somente leitura em quatro camadas |
| [05 — Templates Excel](docs/05-templates-excel.md) | Preservação do original |
| [06 — Riscos](docs/06-riscos-e-limitacoes.md) | Riscos técnicos e mitigação |
| [07 — Plano de fases](docs/07-plano-de-fases.md) | Fases 1 a 8 e status |
| [08 — Decisões](docs/08-decisoes.md) | Decisões adotadas e pendentes |
| [Relatórios de fase](docs/fases/) | O que foi entregue em cada fase |
| [Sistemas de origem](docs/sistemas/) | SysPDV: conexão e mapeamento padrão |

## Como usar no Windows

O Firebird usado é de 32 bits (x86). Por isso o agente roda em **Python 32 bits**,
que funciona tanto no Windows de 32 quanto no de 64 bits.

1. Instale o **Python 3.12 — Windows installer (32-bit)** de
   <https://www.python.org/downloads/windows/>.
2. Dê dois cliques em `instalar.bat` (só na primeira vez).
3. Dê dois cliques em `iniciar-agente.bat`.

O navegador abre sozinho em `http://127.0.0.1:8765`, já pareado com o agente.

### Por que a interface é "aberta pelo agente"?

O agente é o programa que roda no seu computador e lê o Firebird. Ele mesmo entrega as
telas ao navegador, no endereço `http://127.0.0.1:8765` (que só existe no seu
computador). Assim nada passa pela internet, e o navegador não bloqueia a comunicação
— coisa que acontece quando um *site* da internet tenta falar com um programa local.
Um site hospedado continua possível no futuro (Fase 8).

## Como executar (desenvolvimento)

Pré-requisitos: Python 3.11+ (32 bits no Windows com Firebird x86) e Node.js 20+.

```bash
# 1. Agente local
cd agent
python -m venv .venv
.venv\Scripts\activate            # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
python -m app                      # abre a interface no navegador

# 2. Interface (outro terminal)
cd frontend
npm install
npm run dev                        # http://localhost:5173
```

A interface servida pelo agente (http://127.0.0.1:8765) já entra direto, sem código. Pelo servidor de desenvolvimento do Vite o código de pareamento ainda é pedido.

### Interface servida pelo agente

```bash
cd frontend && npm run build       # gera frontend/dist
cd ../agent && python -m app       # abre em http://127.0.0.1:8765
```

## Testes

```bash
cd agent && python -m pytest
cd frontend && npm test
```

## Configuração do agente

Variáveis de ambiente com prefixo `MIGRACAO_` (ou arquivo `agent/.env`):

| Variável | Padrão | Descrição |
|---|---|---|
| `MIGRACAO_PORT` | `8765` | Porta local |
| `MIGRACAO_ALLOWED_ORIGINS` | localhost:8765 e :5173 | Origens autorizadas (JSON) |
| `MIGRACAO_SESSION_TTL_MINUTES` | `60` | Inatividade até a limpeza automática |
| `MIGRACAO_TEMP_ROOT` | pasta temporária do sistema | Onde ficam as pastas de sessão |
| `MIGRACAO_FIREBIRD_CLIENT_LIBRARY` | detecção automática | Caminho do `fbclient.dll` |
| `MIGRACAO_OPEN_BROWSER` | `true` | Abrir o navegador ao iniciar |

O agente recusa iniciar em qualquer endereço que não seja local (`127.0.0.1`).

## Regras absolutas

1. Nenhuma operação que modifique o banco de origem (`INSERT`, `UPDATE`, `DELETE`,
   `ALTER`, `DROP`, `CREATE`...).
2. O template original nunca é alterado; o trabalho é feito sempre em cópias.
3. Senhas e dados de clientes nunca vão para os logs.
