# Fase 2 — Agente local e conexão real com Firebird 2.5

**Status:** entregue; aguardando teste no banco real `SYSPDV_SRV.FDB`.

## Banco do primeiro projeto

Lido apenas o cabeçalho do arquivo (64 bytes, sem abrir no Firebird):

| Item | Valor |
|---|---|
| Arquivo | `SYSPDV_SRV.FDB` (SysPDV) |
| Tamanho | 7,3 GB |
| Formato | ODS 11.2 → Firebird 2.5 ✔ |
| Página | 8.192 bytes |
| Transações pendentes de limpeza | ~1,9 milhão |

O último item confirma que a desativação da coleta de lixo (`no_gc`) é essencial:
sem ela, leituras disparariam limpeza de versões antigas de registros, gravando no
arquivo.

## O que foi desenvolvido

### Agente (`agent/app/firebird/`)
| Arquivo | Função |
|---|---|
| `ods.py` | Lê o cabeçalho do `.FDB` e identifica a versão (ODS) sem abrir o banco |
| `client_library.py` | Localiza o `fbclient.dll` (registro do Windows, `Program Files (x86)`, sistema) e confere se a arquitetura bate com a do Python |
| `driver.py` | Interface de driver + implementação `fdb`. Toda conexão usa transação read-only, `no_gc` e `no_db_triggers`; encerra a transação após cada consulta |
| `sql_guard.py` | Bloqueia tudo que não for leitura — inclusive `GEN_ID(g, n≠0)`, `NEXT VALUE FOR`, `WITH LOCK`, `EXECUTE BLOCK` e múltiplos comandos |
| `integrity.py` | Verificação opcional por SHA-256 antes/depois, em segundo plano, com progresso |
| `service.py` | Conexão ligada à sessão: conectar, testar, desconectar, trocar de banco, limpeza no encerramento |
| `app/tools/pick_file.py` | Diálogo nativo do Windows para escolher o `.FDB` |

Rotas novas: `GET /api/connection/client`, `POST /api/connection/pick-file`,
`POST /api/connection/inspect`, `POST /api/connection/test`, `POST/GET/DELETE
/api/connection`, `POST /api/connection/integrity`.

A senha é usada só no momento da conexão: não fica guardada, não volta nas respostas e
não aparece nos logs (conferido no log do teste de ponta a ponta).

### Interface
- Tela **Conexão**: caminho do arquivo + botão "Selecionar arquivo" (diálogo do
  Windows), leitura automática do cabeçalho (versão, tamanho), usuário, senha, charset,
  servidor opcional, "Testar conexão", "Conectar".
- Cartão do banco conectado: servidor, ODS, dialeto, charsets, tabelas/views, tamanho e
  selos das proteções ativas (somente leitura, coleta de lixo desativada, triggers de
  conexão desativados — ou aviso se o usuário não tiver permissão para desativá-los).
- Verificação de integridade opcional com barra de progresso.
- Dashboard mostra o banco conectado.
- **Pareamento automático**: o agente abre o navegador em
  `http://127.0.0.1:8765/#codigo=…`; a interface lê o código, remove-o da barra de
  endereço e pareia sozinha.

### Windows
- `instalar.bat`: procura Python **32 bits** (`py -3-32`), cria `agent\.venv` e instala
  as dependências.
- `iniciar-agente.bat`: inicia o agente e abre o navegador.
- Conferido que todas as dependências têm pacotes prontos para Windows 32 bits
  (o `uvicorn[standard]` não tem, por isso foi trocado por `uvicorn`).

## Testes executados

- **67 testes no agente** (1 pulado: banco real, que roda no seu computador):
  - Unitários: cabeçalho ODS (2.5, 3.0, inválidos), arquitetura de DLL, 19 casos do
    `sql_guard`.
  - API com driver de teste: caminho/extensão inválidos, Firebird 3 recusado, sessão
    obrigatória, senha errada, ciclo conectar → trocar → desconectar, nova importação
    fecha a conexão, integridade inalterada e alterada.
  - **Integração com Firebird real** (engine 3.0 no ambiente de desenvolvimento, banco
    criado no teste): leitura com acentuação em WIN1252, leitura em lotes de 2.500
    registros, **o Firebird recusou um `UPDATE` mesmo contornando o guard**, transação
    encerrada após cada consulta, arquivo inexistente.
- **6 testes na interface** e build de produção sem erros de tipo.
- **Ponta a ponta no navegador**: abertura com código no endereço, nova importação,
  leitura do cabeçalho, teste de conexão, conexão, desconexão. Sem erros no console.

## Limitações

- Ainda não testado contra o Firebird **2.5** real — o ambiente de desenvolvimento só
  tem o 3.0. O teste de aceite é no seu computador (abaixo).
- Cópia de trabalho do `.FDB` e modo embedded não implementados (ver D11).
- Se o usuário não for SYSDBA/dono, os triggers de conexão ficam ativos (aviso na tela).
- O agente ainda não é um `.exe`; roda pelo `iniciar-agente.bat`.

## Teste de aceite no seu computador

1. Instalar Python 3.12 32 bits, rodar `instalar.bat`, depois `iniciar-agente.bat`.
2. Nova importação → Conexão → Selecionar arquivo → `SYSPDV_SRV.FDB`.
3. Informar usuário/senha → Testar conexão → Conectar.
4. Conferir os selos de proteção e o número de tabelas.
5. Opcional, **com o SysPDV fechado**: registrar a assinatura inicial antes de
   conectar e conferir que, ao desconectar, o resultado é "não foi alterado".

Teste automatizado contra o banco real (somente leitura):

```bat
cd agent
set MIGRACAO_TEST_FDB=C:\Users\Jeferson Sousa\Desktop\MigracaoMix\SYSPDV_SRV.FDB
set MIGRACAO_TEST_FDB_PASSWORD=sua_senha
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest tests\test_firebird_integration.py -k banco_real
```
