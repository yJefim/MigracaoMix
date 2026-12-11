# Fase 5 — Mapeamento de campos e relacionamentos

**Status:** entregue; aguardando teste com o SysPDV real.

## Como funciona

A tela **Mapeamento** tem seis passos:

1. **Tabela principal** — cada registro dela vira uma linha da planilha (para
   Mercadorias, a tabela de produtos). As tabelas marcadas no Explorador aparecem como
   atalho.
2. **Relacionamentos** — outras tabelas (seção, grupo, estoque…). Sempre `LEFT JOIN`:
   nenhum produto é perdido por falta de seção. Cada relacionamento pode ter
   **condições fixas** (ex.: `LOJA = 1`). Botão **Sugerir**:
   - chaves estrangeiras declaradas no banco;
   - colunas com o mesmo nome da chave primária de outra tabela (ex.:
     `PRODUTO.SEC_COD` → `SECAO.SEC_COD`), marcadas "confirme" — nome igual não
     garante a mesma informação.
3. **Filtros** (opcional) — ex.: só produtos ativos. Valores vão como parâmetros,
   nunca dentro do SQL.
4. **Variáveis do template** — para cada variável: campo do banco, valor fixo ou não
   preencher. **Sugerir campos** compara os nomes das colunas com sinônimos
   (ex.: preço ↔ PRVENDA, PRECO_VENDA, VLR_VENDA; EAN ↔ CODBARRA, GTIN…) e marca as
   escolhas como "sugerido" até você confirmar ou trocar. As regras de cada variável
   aparecem ao lado.
5. **Opções da migração**
   - **Enviar estoque** (liga/desliga).
   - **Conversão CSOSN → CST**: "Verificar CSOSN" lê os valores do campo do CST no banco,
     lista os CSOSNs encontrados com a quantidade de mercadorias, e você marca cada um
     e escolhe o CST. A tela começa com uma sugestão (102→00, 500→60, 900→90…).
6. **Validar e ver prévia**
   - **Validar** conta as linhas e detecta **registros multiplicados** por
     relacionamentos (ex.: estoque com uma linha por loja). Nesse caso pede uma
     condição fixa.
   - **Prévia** (10 a 200 registros) mostra os valores **como irão para a planilha**,
     já com todas as regras aplicadas: vermelho = erro, amarelo = aviso, azul = valor
     ajustado (passe o mouse para ver o motivo).

As alterações são guardadas na importação automaticamente. **Mapeamentos salvos**
guardam a configuração para reutilizar em outro cliente com o mesmo sistema — sem
senha, sem caminho do banco e sem dados (pasta `%APPDATA%\MigracaoMix\mapeamentos`).

Desconectar ou trocar de banco descarta o mapeamento da importação (não mistura
bancos); os mapeamentos salvos continuam disponíveis.

Variáveis sem origem ficam em branco, **exceto** as que têm regra de preenchimento
definida por você (código numerado, embalagem UN, seção GERAL, balança F).

## O que foi desenvolvido

### Agente (`agent/app/mapping/`)
| Arquivo | Função |
|---|---|
| `modelo.py` | Mapeamento (principal, relacionamentos, condições fixas, filtros, origens, opções) e validação contra o banco e o template |
| `consulta.py` | Monta o SELECT (`t0`, `t1`…, colunas `C0`…, chave `K0`…), as contagens e a consulta que detecta registros multiplicados; tudo passa pelo `sql_guard` |
| `sugestoes.py` | Sugestões de relacionamentos e de campos |
| `servico.py` | Validação com contagens, prévia com as transformações, valores distintos, CSOSN, mapeamentos salvos |

Rotas: `GET/PUT /api/mapping`, `POST /api/mapping/sugestoes`, `POST /api/mapping/validar`,
`POST /api/mapping/previa`, `GET /api/mapping/valores`, `GET /api/mapping/csosn`,
`GET/POST /api/mapping/salvos`, `POST /api/mapping/salvos/{id}/carregar`,
`DELETE /api/mapping/salvos/{id}`.

Também: erros de valor maior que o campo (ex.: filtro "SIM" num `CHAR(1)`) agora têm
mensagem clara, e uma falha ao fechar cursor não esconde mais o erro original.

## Testes executados

- **Agente: 248 testes** (1 pulado: banco real). Novos, num **banco estilo PDV** criado
  no teste (produtos com prefixo `PRO_`, seção ligada só pelo nome, estoque por loja,
  CSOSN 102/500/900, NCM com 7 dígitos, campos vazios, produto inativo):
  - sugestões de relacionamento (por nome e por chave declarada) e de **todos** os
    campos esperados;
  - validação sem duplicação; estoque por loja **multiplica 2 produtos** e a condição
    `LOJA = 1` resolve;
  - filtro de ativos; valor malicioso no filtro tratado como texto; valor maior que o
    campo com mensagem clara;
  - obrigatória sem campo é erro, mas embalagem/seção/código (com padrão) não;
  - prévia com as regras: preço 12.90/5.00/3.46, NCM com zero, embalagem UN, seção
    GERAL, balança S/N → T/F, CSOSN convertido, CST normal mantido;
  - CSOSN sem conversão aparece como erro; contagem de CSOSNs encontrados;
  - estoque enviado e não enviado; código numerado quando sem campo; valor fixo;
  - salvar, listar, carregar em nova importação, excluir; arquivo salvo sem senha,
    caminho ou dados; identificadores maliciosos recusados.
- **Interface: 16 testes** e build sem erros.
- **Ponta a ponta no navegador**: conectar → template Mercadorias → tabela principal →
  sugestão de relacionamento → sugerir campos → verificar e aplicar CSOSN → validar →
  prévia → salvar mapeamento. Sem erros no console.

## Limitações

- Ainda não testado no SysPDV real (estrutura desconhecida até agora).
- Um relacionamento usa cada tabela uma vez (sem incluir a mesma tabela duas vezes com
  papéis diferentes).
- Mercadorias com grade (Principal/Variação) ainda não têm montagem automática — por
  enquanto, uma linha por produto.
- Condições de relacionamento 1:N só se resolvem com condição fixa; agregações (somar
  estoque de todas as lojas) ficam para uma próxima etapa, se forem necessárias.

## Atualização: sistemas de origem (SysPDV)

- **Nova importação** pergunta o sistema de origem: SysPDV, GDoor (em breve),
  EasyAssist (em breve) ou Outros.
- **SysPDV:** conexão só com o arquivo (usuário, senha e charset no agente) e
  **mapeamento padrão para Mercadorias**, aplicado sozinho com as 9 tabelas e os 16 campos
  definidos — ver [`docs/sistemas/syspdv.md`](../sistemas/syspdv.md).
- Novo modo de relacionamento **"só o primeiro registro"** (usado em PRODUTOAUX).
- Tela Template enxuta: detalhes dos campos atrás de "Ver detalhes do template".
- **265 testes no agente** (17 novos do SysPDV, com banco de teste das mesmas tabelas),
  16 na interface, fluxo completo no navegador sem erros.

## Atualização: menu e prévia

- **Explorador** retirado do menu (o código continua no projeto). Etapas: Conexão →
  Template → Mapeamento → Processamento → Resultado. Depois de conectar, o botão leva
  direto ao Template.
- **Prévia com todas as colunas do template**, na ordem do template (B até AW em
  Mercadorias). Colunas sem origem aparecem marcadas "em branco". A planilha gerada
  também mantém todas as colunas e a ordem, porque parte de uma cópia do template.
