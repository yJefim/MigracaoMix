# 05 — Templates Excel sem modificá-los

## 5.1 Isolamento do original

1. O upload grava o arquivo na pasta da sessão como `template_original.xlsx`
   (somente leitura) e registra seu SHA-256.
2. Análise e escrita acontecem em uma **cópia byte a byte** (`template_trabalho.xlsx`).
3. A planilha final recebe o nome fixo do template (campo `arquivo_saida` do
   catálogo), por exemplo `TEMPLATE MERCADORIAS.XLSX`. Template enviado pelo usuário:
   `TEMPLATE <NOME DO ARQUIVO>.XLSX`. O original nunca é sobrescrito (D51).
4. Ao final, o hash do original é conferido.

## 5.2 Inventário do template

O `inspector` identifica: abas, linha e posição dos cabeçalhos, células mescladas,
tabelas do Excel, validações, fórmulas e formatação condicional.

Também detecta recursos que **o openpyxl não preserva** — imagens, gráficos, formas,
controles de formulário, macros, algumas validações avançadas (listas que apontam para
outra aba). O usuário é **avisado antes** de configurar o mapeamento.

## 5.3 Detecção de cabeçalhos

Cabeçalhos nem sempre estão na linha 1. O sistema sugere a linha por heurística (linha
com mais textos e formatação de cabeçalho) e o usuário confirma.

## 5.4 Escrita

- Dados a partir da linha seguinte ao cabeçalho, **só nas colunas mapeadas**.
- Estilo da primeira linha de dados do template replicado em cada nova linha.
- Tabelas do Excel e intervalos de validação estendidos até a última linha preenchida.
- Arquivo marcado para recalcular fórmulas ao abrir (o openpyxl preserva fórmulas mas não
  as calcula).
- Limite do Excel: 1.048.576 linhas por aba — avisado antes da geração.

## 5.5 Plano B: injeção de XML

O `.xlsx` é um ZIP. Um segundo escritor pode alterar **somente o XML da aba preenchida**
e copiar o resto do arquivo intacto. É o método mais fiel e mais econômico em memória.
A interface do `writer` nasce preparada para as duas estratégias; o plano B é
implementado se os templates reais exigirem.
