# Variáveis do template Mercadorias (versão 5)

Gerado a partir de `agent/app/perfis/mercadorias.json` (fonte oficial). Cabeçalhos e descrições foram copiados do próprio template; obrigatoriedade e regras de preenchimento foram definidas pelo usuário em 11/12/2026.

- Aba: **Mercadorias** · cabeçalho na linha 1 · dados a partir da linha **3** · coluna A só de rótulos

## Observações

- Os dados começam na linha 3 (a linha com a instrução "Inseriar apartir desta linha..."); a coluna A é só de rótulos e não recebe dados.
- Obrigatórias: código, descrição, embalagem, NCM, preço, CST, solicitar balança, exportar balança e seção. Da coluna R (marca) até AW, tudo é opcional.
- Valores padrão quando a origem vem vazia: código numerado a partir de 1, embalagem UN, seção GERAL, balança F.
- Mercadorias com grade: uma linha "Principal" e linhas "Variação" com o mesmo Grupo da grade. Preço, custo e estoque somente nas variações.
- Códigos (EAN, NCM, CEST, CST, CPF/CNPJ) são gravados como texto para preservar zeros à esquerda.

## Variáveis

| Coluna | Cabeçalho | Variável | Tipo | Obrig. | Regras | Observação |
|---|---|---|---|---|---|---|
| B | codigo | `codigo` | texto | **sim** | não pode repetir; vazio → numera 1, 2, 3… | Obrigatório. Se a mercadoria não tiver código na origem, é gerada uma numeração a partir de 1 (pulando códigos já usados por outras mercadorias). |
| C | descrição | `descricao` | texto | **sim** |  | O sistema de destino organiza mercadorias principais e variações a partir da descrição. |
| D | gtin/ean | `gtin_ean` | texto | não | 8/13/14 dígitos; remove letras e símbolos; completa com zeros até o padrão | Opcional. Só números: letras, espaços e símbolos são removidos. Se faltar dígito, completa com zeros à esquerda até o próximo padrão (até 7 dígitos → 8; de 9 a 12 → 13). Com mais de 14 dígitos, aparece como inconsistência. |
| E | embalagem | `embalagem` | texto | **sim** | até 6 caracteres; vazio → **UN** | Obrigatório. Sem embalagem na origem, preenche com UN. |
| F | ncm | `ncm` | texto | **sim** | 8 dígitos; completa com zeros até 8 | Obrigatório. Código numérico de 8 dígitos; quando vier com menos, completa com zeros à esquerda. |
| G | cest | `cest` | texto | não | 7 dígitos | Opcional. Quando informado, 7 dígitos. |
| H | preço | `preco` | numero | **sim** | sempre 2 casas; ≥ 0 | Obrigatório. Sempre com 2 casas decimais e vírgula (12 vira 12,00); valores com mais casas são arredondados. |
| I | cst | `cst` | texto | **sim** | 2 dígitos; completa com zeros até 2; converte CSOSN → CST | Obrigatório. Se a origem trouxer CSOSN (Simples Nacional), a migração mostra os CSOSNs encontrados (ex.: 102, 500, 900) para escolher o CST de cada um. |
| J | Solicitar Balança | `solicitar_balanca` | logico | **sim** | T \| F; vazio → **F** | Usa o campo de balança da origem, se existir (S/N, 1/0 e Sim/Não viram T/F). Sem esse campo, preenche com F. |
| K | Exportar p/ Balança | `exportar_balanca` | logico | **sim** | T \| F; vazio → **F** | Usa o campo de balança da origem, se existir (S/N, 1/0 e Sim/Não viram T/F). Sem esse campo, preenche com F. |
| L | custo unitário | `custo_unitario` | numero | não | sempre 2 casas; ≥ 0 | Opcional. Quando informado, sempre com 2 casas decimais. Em mercadorias com grade, só nas variações. |
| M | estoque | `estoque` | numero | não | sempre 2 casas; envio opcional | Opcional. Sempre com 2 casas decimais (arredondamento comercial). Na migração, você escolhe se envia o estoque ou deixa a coluna vazia. Em mercadorias com grade, só nas variações. |
| N | referência | `referencia` | texto | não |  |  |
| O | seção | `secao` | texto | **sim** | vazio → **GERAL** | Obrigatório. Sem seção na origem, preenche com GERAL. |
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

## Conversão CSOSN → CST

Quando o sistema de origem usa CSOSN (Simples Nacional), a etapa de mapeamento lista os CSOSNs encontrados nos dados (ex.: *102, 500, 900*), com a quantidade de mercadorias de cada um. Você marca cada CSOSN e escolhe o CST de destino. A tela começa com esta sugestão, que pode ser alterada:

| CSOSN | CST sugerido |
|---|---|
| 101 | 00 |
| 102 | 00 |
| 103 | 40 |
| 201 | 10 |
| 202 | 10 |
| 203 | 10 |
| 300 | 41 |
| 400 | 40 |
| 500 | 60 |
| 900 | 90 |

## Ordem das transformações

1. Envio opcional desligado (estoque) → célula vazia.
2. Limpeza do texto; balança S/N, 1/0, Sim/Não → T/F; código de barras só com números.
3. CSOSN → CST pela tabela escolhida.
4. Vazio → numeração (código) ou valor padrão (UN, GERAL, F).
5. Zeros à esquerda (NCM 8 dígitos, CST 2 dígitos, código de barras até 8, 13 ou 14).
6. Casas fixas (preço, custo e estoque com 2 casas, arredondamento comercial; exibidos com vírgula).
7. Validação final — o que sobrar aparece como inconsistência antes de gerar.

## Ponto a confirmar

- **CST com 3 dígitos na origem** (origem + CST, ex.: `060`): ainda não é tratado; se o SysPDV gravar assim, ajustamos no mapeamento.
