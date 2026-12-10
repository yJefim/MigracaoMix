# Variáveis do template Mercadorias

Gerado a partir de `agent/app/perfis/mercadorias.json` (fonte oficial). Cabeçalhos e descrições foram copiados do próprio template.

- Aba: **Mercadorias** · cabeçalho na linha 1 · dados a partir da linha **3** · coluna A só de rótulos

## Observações

- Os dados começam na linha 3 (a linha com a instrução "Inseriar apartir desta linha..."); a coluna A é só de rótulos e não recebe dados.
- Mercadorias com grade: uma linha "Principal" e linhas "Variação" com o mesmo Grupo da grade. Preço, custo e estoque somente nas variações.
- O template não tem linha OBRIGATÓRIO; somente a descrição foi marcada como obrigatória até confirmação.
- Códigos (EAN, NCM, CEST, CST, CPF/CNPJ) devem ser gravados como texto para preservar zeros à esquerda.

## Variáveis

| Coluna | Cabeçalho | Variável | Tipo | Obrig. | Regras | Observação |
|---|---|---|---|---|---|---|
| B | codigo | `codigo` | texto | não |  | Código interno da mercadoria no sistema de origem. |
| C | descrição | `descricao` | texto | **sim** |  | O sistema de destino organiza mercadorias principais e variações a partir da descrição. |
| D | gtin/ean | `gtin_ean` | texto | não | 8/13/14 dígitos | Gravar como texto para não perder zeros à esquerda. |
| E | embalagem | `embalagem` | texto | não | até 6 caracteres | Sigla da unidade, ex.: UN, KG, CX. |
| F | ncm | `ncm` | texto | não | 8 dígitos |  |
| G | cest | `cest` | texto | não | 7 dígitos |  |
| H | preço | `preco` | numero | não | até 2 casas; ≥ 0 | Em mercadorias com grade, só nas linhas de variação. |
| I | cst | `cst` | texto | não | 2 dígitos | CST do ICMS com 2 dígitos (zeros à esquerda). |
| J | Solicitar Balança | `solicitar_balanca` | logico | não | T \| F | T = Sim, F = Não. |
| K | Exportar p/ Balança | `exportar_balanca` | logico | não | T \| F | T = Sim, F = Não. |
| L | custo unitário | `custo_unitario` | numero | não | até 2 casas; ≥ 0 | Em mercadorias com grade, só nas linhas de variação. |
| M | estoque | `estoque` | numero | não | até 3 casas | Em mercadorias com grade, só nas linhas de variação. |
| N | referência | `referencia` | texto | não |  |  |
| O | seção | `secao` | texto | não | vazio = seção GERAL |  |
| P | grupo | `grupo` | texto | não | vazio = grupo GERAL |  |
| Q | subgrupo | `subgrupo` | texto | não | vazio = subgrupo GERAL |  |
| R | marca | `marca` | texto | não | vazio = marca "Nenhum" |  |
| S | peso | `peso` | numero | não | ≥ 0; vazio = sem peso |  |
| T | altura | `altura` | numero | não | ≥ 0; vazio = sem altura |  |
| U | largura | `largura` | numero | não | ≥ 0; vazio = sem largura |  |
| V | comprimento | `comprimento` | numero | não | ≥ 0; vazio = sem comprimento |  |
| W | dias de validade | `dias_validade` | inteiro | não | ≥ 0 |  |
| X | CST PIS/COFINS | `cst_pis_cofins` | texto | não | 2 dígitos |  |
| Y | CST IPI | `cst_ipi` | texto | não | 2 dígitos |  |
| Z | EnquadramentoIpi | `enquadramento_ipi` | texto | não | 5 dígitos |  |
| AA | Tipo | `tipo_mercadoria` | texto | não | 2 dígitos; vazio = 0 (mercadoria para revenda) | A descrição diz "duas casas decimais"; interpretado como código de 2 dígitos (00 a 99) — confirmar. |
| AB | Origem | `origem` | texto | não | 1 dígitos; vazio = 0 (nacional) | A descrição diz "uma casa decimal"; interpretado como código de 1 dígito (0 a 8) — confirmar. |
| AC | % IPI | `perc_ipi` | numero | não | ≥ 0 |  |
| AD | % PIS | `perc_pis` | numero | não | ≥ 0 |  |
| AE | % COFINS | `perc_cofins` | numero | não | ≥ 0 |  |
| AF | Descrição Adicional | `descricao_adicional` | texto | não |  |  |
| AG | Benef. Fiscal | `beneficio_fiscal` | texto | não |  |  |
| AH | Observações | `observacoes` | texto | não |  |  |
| AI | Estoque Mínimo | `estoque_minimo` | numero | não | até 3 casas; ≥ 0 |  |
| AJ | Estoque Máximo | `estoque_maximo` | numero | não | até 3 casas; ≥ 0 |  |
| AK | % Redução de ICMS | `perc_reducao_icms` | numero | não | até 4 casas; ≥ 0 | Perfil tributário estadual. |
| AL | % ICMS | `perc_icms` | numero | não | até 2 casas; ≥ 0 | Perfil tributário estadual. |
| AM | Nat. Receita PIS/COFINS | `nat_receita_pis_cofins` | texto | não |  | Perfil tributário federal. |
| AN | CNPJ/CPF fornecedor | `cnpj_cpf_fornecedor` | texto | não | 11/14 dígitos | Somente dígitos: CPF (11) ou CNPJ (14). |
| AO | Class Trib (CBS/IBS) | `class_trib_cbs_ibs` | texto | não |  | cClassTrib da reforma tributária (CBS/IBS). |
| AP | Class Trib (IS) | `class_trib_is` | texto | não |  | cClassTrib do Imposto Seletivo. |
| AQ | Cód. Adicional | `cod_adicional_referencia` | texto | não | vários, separados por `;` | Pode se repetir entre mercadorias. Os dois campos AQ e AR têm o cabeçalho "Cód. Adicional"; foram diferenciados pela descrição. |
| AR | Cód. Adicional | `cod_adicional` | texto | não | vários, separados por `;`; não pode repetir | NÃO pode se repetir em nenhuma mercadoria. |
| AS | % ICMS ST | `perc_icms_st` | numero | não | até 2 casas; ≥ 0 | Perfil tributário estadual. |
| AT | Localização | `localizacao` | texto | não |  |  |
| AU | anvisa | `anvisa` | texto | não |  |  |
| AV | Grupo da grade | `grupo_grade` | texto | não | vazio = mercadoria comum (sem grade) | Mesmo valor para a principal e suas variações. |
| AW | Tipo da linha | `tipo_linha` | lista | não | Principal \| Variação; vazio = mercadoria comum | Lista de validação já existente no template (AW3:AW1000). |

## Pontos a confirmar

1. **Obrigatórias:** o template não tem linha OBRIGATÓRIO. Hoje só `descricao` está marcada. Há outras?
2. **`tipo_mercadoria` (AA):** a descrição diz "duas casas decimais" — tratado como código de 2 dígitos (00 a 99).
3. **`origem` (AB):** "uma casa decimal" — tratado como código de 1 dígito (0 a 8).
4. **`cst` (I):** 2 dígitos, sem a origem na frente.
5. **Dimensões e percentuais** (peso, altura, largura, comprimento, % IPI/PIS/COFINS): o template não define casas decimais; nenhuma regra de casas foi imposta.
