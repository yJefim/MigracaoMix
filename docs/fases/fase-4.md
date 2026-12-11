# Fase 4 — Importação e leitura do template Excel

**Status:** entregue; primeiro template: **Mercadorias**.

## Templates recebidos

Os quatro templates seguem o mesmo padrão de importação:

| Linha | Conteúdo |
|---|---|
| "COLUNA" na coluna A | nomes dos campos (B em diante) |
| seguinte | descrição/regra de cada campo |
| "OBRIGATÓRIO" (opcional) | SIM/NÃO |
| "EXEMPLO" (opcional) | exemplo |
| "Inseriar apartir desta linha…" | **primeira linha de dados** |

| Template | Aba | Campos | Obrigatórios | Dados a partir da |
|---|---|---|---|---|
| Mercadorias | Mercadorias | 48 (B–AW) | não informado | linha 3 |
| Clientes | Clientes e Fornecedores | 26 | 13 | linha 4 |
| Contas a Pagar | Contas a Pagar | 22 | 4 | linha 5 |
| Contas a Receber | Contas a Receber | 22 | 5 | linha 5 (sem linha de instrução) |

No de Mercadorias, a validação de lista `Principal,Variação` já começa em `AW3`,
confirmando que os dados entram na própria linha da instrução. A coluna A é só de
rótulos e nunca recebe dados.

## Variáveis de Mercadorias

48 variáveis em `agent/app/perfis/mercadorias.json`, com tabela legível em
[`docs/perfis/mercadorias.md`](../perfis/mercadorias.md). Cada variável tem chave
única, tipo, obrigatoriedade, significado do vazio e regras (dígitos, tamanho, casas
decimais, mínimo, valores permitidos, listas com `;`, unicidade).

Os dois campos com cabeçalho repetido **"Cód. Adicional"** foram separados pela
descrição: `cod_adicional_referencia` (AQ, pode repetir) e `cod_adicional` (AR, não
pode repetir).

O perfil é reconhecido automaticamente quando o template enviado tem os mesmos
cabeçalhos nas mesmas colunas; diferenças pequenas (até 10%) são listadas. Templates
sem perfil (como os outros três, por enquanto) recebem variáveis criadas a partir dos
cabeçalhos, com a obrigatoriedade da linha OBRIGATÓRIO quando existir.

A função `validar_valor` já confere um valor contra as regras da variável (erro ou
aviso); será usada na prévia (Fase 5) e na geração (Fase 6).

## O que foi desenvolvido

### Agente
| Arquivo | Função |
|---|---|
| `excel/storage.py` | Recebe o upload: valida extensão, assinatura ZIP, tamanho (20 MB), tamanho descompactado e taxa de compressão (proteção contra *zip bomb*), caminhos internos e macros. Grava o **original somente leitura** com SHA-256 e cria a cópia de trabalho |
| `excel/inspector.py` | Detecta o layout (padrão de importação ou genérico), colunas, descrições, obrigatoriedade, exemplos, linhas já preenchidas, validações, mesclagens, formatação condicional, fórmulas. Examina o pacote para achar recursos que o openpyxl não preserva (imagens, gráficos, tabelas dinâmicas, validações estendidas…) |
| `excel/service.py` | Template da sessão, escolha de aba, ajuste manual das linhas |
| `perfis/modelo.py` | Modelo de perfil/variáveis, reconhecimento, variáveis genéricas, validação de valores |
| `perfis/mercadorias.json` | As 48 variáveis de Mercadorias |
| `sessions/manager.py` | Limpeza agora apaga também arquivos somente leitura (o Windows os protege) |

Rotas: `POST/GET/DELETE /api/template`, `PUT /api/template/sheet`,
`GET /api/template/profiles`.

Dependências novas (todas com pacote para Windows 32 bits, conferido): `openpyxl`,
`defusedxml`, `python-multipart`.

### Interface — tela Template
- Envio do `.xlsx`; selo **"original preservado"** (conferido pelo SHA-256).
- Perfil reconhecido com as observações do perfil; aviso se não houver perfil.
- Estrutura detectada (linhas de cabeçalho, descrição, obrigatório, exemplo, início
  dos dados) com **ajuste manual** e "voltar ao automático".
- Avisos de recursos não preservados e de linhas já preenchidas.
- Tabela de variáveis com busca e filtros (todas, obrigatórias, com regras).
- Dashboard mostra o template carregado.

## Testes executados

- **Agente: 168 testes** (1 pulado: banco real). Novos:
  - Layout dos **4 templates reais**; detalhes de Mercadorias; exemplo de Contas a Pagar.
  - Recursos não preservados detectados (imagem, gráfico, tabela dinâmica).
  - Original byte a byte idêntico, somente leitura, cópia de trabalho separada.
  - Arquivos recusados: extensão errada, vazio, não-Excel, com macros, *zip bomb*.
  - Perfil Mercadorias: 48 variáveis únicas, reconhecimento exato, reconhecimento com
    diferença, Clientes **não** reconhecido como Mercadorias, variáveis genéricas.
  - 27 casos de validação de valores (EAN, NCM, CEST, preço, T/F, Principal/Variação,
    CPF/CNPJ, listas com `;`…).
  - API: upload, ajuste de linhas, arquivo inválido, remoção e nova importação apagam
    a pasta do template (inclusive o original somente leitura).
- **Interface: 11 testes** e build sem erros.
- **Ponta a ponta no navegador** com o `TEMPLATE_MERCADORIAS.xlsx` real: upload,
  reconhecimento, busca de variáveis, dashboard. Sem erros no console.

## Limitações

- Só Mercadorias tem perfil; Clientes e Contas usam variáveis genéricas até terem perfil.
- A escrita na planilha (Fase 6) ainda não existe; o openpyxl não aplica sozinho o
  estilo de coluna do template às células novas — isso será tratado na geração.

## Atualização: regras de Mercadorias definidas pelo usuário (perfil versão 2)

- Obrigatórias: código, descrição, embalagem, NCM, preço, CST, solicitar e
  exportar balança, seção. CEST é opcional (confirmado em 11/12/2026). Da coluna R até AW, tudo opcional.
- Código vazio → numeração a partir de 1 (pulando códigos usados); embalagem vazia → UN;
  seção vazia → GERAL; balança sem campo na origem → F (S/N, 1/0, Sim/Não → T/F).
- NCM completado com zeros à esquerda até 8 dígitos; CST até 2 dígitos.
- Preço sempre com 2 casas (12 → 12,00); custo opcional, com 2 casas quando informado.
- CSOSN encontrado na origem → tela de conversão para CST (na etapa de mapeamento).
- Estoque com envio opcional, escolhido na migração.

Motor de transformação em `agent/app/perfis/transformacao.py`, com 47 testes cobrindo
cada regra. Tabela completa em [`docs/perfis/mercadorias.md`](../perfis/mercadorias.md).

## Atualização: biblioteca de templates

Os 4 templates ficam guardados no agente, em `agent/app/modelos/`, com o catálogo
`catalogo.json` (id, nome, arquivo, descrição e SHA-256). Na tela Template aparecem
como cartões — Mercadorias, Clientes e Fornecedores, Contas a Pagar, Contas a Receber —
e basta clicar em **Usar este template**. Enviar outro `.xlsx` continua possível em
"Usar outro arquivo".

- O arquivo da biblioteca nunca é aberto para escrita: ao escolher, ele é copiado para a
  sessão pelo mesmo caminho de um upload (original somente leitura + cópia de trabalho).
- O SHA-256 do catálogo confere se o arquivo da biblioteca continua o mesmo; se tiver sido
  alterado, o cartão mostra "arquivo alterado" e o uso é recusado.
- Rotas: `GET /api/template/library`, `POST /api/template/library/{id}`.
- Para incluir um template novo na biblioteca: copiar o `.xlsx` para `agent/app/modelos/`
  e acrescentar uma entrada no `catalogo.json` com o SHA-256 do arquivo.

Testes novos: listagem dos 4, uso de cada um (aba, colunas, perfil, arquivo da
biblioteca intacto), origem "upload", id inexistente, arquivo da biblioteca alterado,
sessão obrigatória — **224 testes no agente**.
