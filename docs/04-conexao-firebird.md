# 04 — Estratégia de conexão local com Firebird 2.5

> **Status:** implementado na Fase 2 (ver `docs/fases/fase-2.md`). A cópia de trabalho
> (4.3) e o modo embedded (4.2) ficaram para depois: o primeiro banco tem 7,3 GB e
> há servidor Firebird instalado.

## 4.1 Seleção do arquivo

O navegador **não informa o caminho real** de um arquivo escolhido pelo usuário, e o
Firebird precisa desse caminho. Por isso o explorador de arquivos é feito pelo agente:

- **(a) Padrão:** o agente abre o diálogo nativo do sistema operacional ao clicar em
  "Selecionar .FDB" e devolve o caminho escolhido.
- **(b) Alternativa (acesso remoto):** o agente expõe navegação de pastas restrita às
  extensões `.FDB` / `.GDB`, exibida pelo frontend.

## 4.2 Servidor ou embedded

O agente tenta, nesta ordem:

1. **Servidor Firebird local**, se houver (comum quando um ERP usa o banco):
   `localhost:C:\caminho\banco.fdb`.
2. **Firebird Embedded 2.5**, incluído no agente, quando não há servidor.

Se um servidor estiver com o arquivo aberto, o embedded não consegue abri-lo. O agente
detecta a situação e explica ao usuário.

## 4.3 Garantia de somente leitura (quatro camadas)

"Transação somente leitura" **não garante sozinha** que o arquivo fique intacto no
Firebird 2.5. Por isso:

| Camada | Como | Protege contra |
|---|---|---|
| Transação read-only | TPB `isc_tpb_read`, read committed | Qualquer escrita via SQL |
| `no_gc` na conexão | Parâmetro de conexão do `fdb` | Coleta de lixo cooperativa, que grava no arquivo durante leituras |
| `no_db_triggers` na conexão | Parâmetro de conexão do `fdb` | Triggers `ON CONNECT` que façam escritas |
| SQL só pelo builder | `query_builder` + `sql_guard` | Comandos que não sejam `SELECT` |

### Cópia de trabalho (recomendada quando o banco não está em uso)

O agente copia o `.FDB` para a pasta temporária da sessão e conecta **na cópia**. O
original fica garantido byte a byte. Em todos os modos, o agente calcula o **SHA-256 do
original antes e depois** da sessão e alerta se houver diferença.

Bancos muito grandes ou em uso por servidor usam conexão direta com as quatro camadas.

> **Importante (constatado na Fase 3):** mesmo somente leitura, toda conexão faz o
> Firebird gravar no cabeçalho do arquivo o número da próxima transação e da conexão.
> Nenhum dado muda, mas a data de modificação e o hash do arquivo mudam. Por isso a
> conferência por hash foi retirada; ela só faz sentido com a cópia de trabalho.

## 4.4 Verificações antes de conectar

- **Versão do arquivo (ODS):** lida do cabeçalho do `.FDB`. Arquivos de Firebird 3+
  (ODS 12+) não abrem no 2.5 — mensagem clara em vez de erro técnico.
- **Charset:** bancos brasileiros frequentemente usam `NONE` com dados em `WIN1252`.
  O charset é configurável e o explorador mostra amostra para conferir acentuação.

## 4.5 Leitura de metadados (Fase 3)

Tabelas de sistema usadas: `RDB$RELATIONS`, `RDB$RELATION_FIELDS`, `RDB$FIELDS`,
`RDB$RELATION_CONSTRAINTS`, `RDB$REF_CONSTRAINTS`, `RDB$INDEX_SEGMENTS`.

Relacionamentos sugeridos por nome de coluna são apenas **hipóteses** e sempre exigem
confirmação do usuário.

## 4.6 Extração (Fase 6)

- Leitura em streaming com `fetchmany` (não paginação por `SKIP`, que fica lenta em
  tabelas grandes).
- A **tabela principal** define a granularidade: 1 linha da planilha = 1 registro dela.
- Joins 1:N são detectados comparando contagens; o usuário escolhe a regra (primeiro
  registro, concatenar, agregar).
