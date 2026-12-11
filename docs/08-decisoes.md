# 08 — Decisões

## Decisões adotadas

| # | Decisão | Motivo |
|---|---|---|
| D1 | O backend FastAPI é o agente local | Dados nunca saem do computador do usuário |
| D2 | Nenhum endpoint aceita SQL livre | Regra absoluta de somente leitura |
| D3 | Quatro camadas de proteção de leitura + hash | Transação read-only sozinha não basta no FB 2.5 |
| D4 | Seleção de `.FDB` feita pelo agente | Navegador não fornece caminho real |
| D5 | Interface de driver Firebird | Futuras versões (3/4/5) |
| D6 | Template sempre em cópia, com hash | Original jamais alterado |
| D7 | Tabela principal define a granularidade | Evitar duplicação em joins 1:N |
| D8 | Data e hora no nome do arquivo gerado | Não sobrescrever gerações do mesmo dia |
| D9 | Agente em **Python 32 bits (x86)** | O Firebird instalado é x86; um agente 32 bits carrega o mesmo `fbclient.dll` e roda em Windows de 32 e 64 bits |
| D10 | `uvicorn` sem extras `[standard]` | Os extras não têm pacotes para Windows 32 bits |
| D11 | Conexão direta com as quatro camadas como padrão (sem cópia de trabalho) | O banco do primeiro projeto tem 7,3 GB; a cópia fica para uma fase posterior, se necessária |
| D12 | Interface servida pelo agente, que abre o navegador já pareado | O usuário não digita código; o navegador não bloqueia o acesso |
| D13 | ~~Verificação de integridade (SHA-256)~~ **retirada na Fase 3** | Toda conexão Firebird, mesmo somente leitura, atualiza contadores de transação no cabeçalho; o hash sempre acusaria mudança sem que dados tivessem mudado |
| D14 | Estrutura do banco lida uma vez por conexão | Tabelas de sistema são pequenas; evita reler a cada clique. Botão "Atualizar estrutura" relê |
| D15 | Contagem de registros só sob demanda | `COUNT(*)` percorre a tabela inteira; num banco de 7 GB pode levar minutos |
| D16 | Seleção de tabelas guardada na sessão e descartada ao trocar de banco | Não misturar dados de bancos diferentes (seção 9 da especificação) |
| D17 | Variáveis de cada template em **perfis JSON** (`agent/app/perfis/`), reconhecidos pelos cabeçalhos | Editáveis sem programar; sem dados de clientes; reaproveitados em toda importação |
| D18 | Dados de Mercadorias a partir da **linha 3**; coluna A nunca recebe dados | A validação "Principal,Variação" do próprio template começa em AW3 |
| D19 | Planilhas com macros recusadas | Risco de segurança e o openpyxl não as preserva |
| D20 | Templates de exemplo versionados em `agent/tests/fixtures/templates` | São modelos vazios (sem dados de clientes) e garantem os testes |
| D21 | Regras de Mercadorias definidas pelo usuário (perfil versão 2) | Ver `docs/perfis/mercadorias.md` |
| D22 | Código vazio numerado a partir de 1, **pulando códigos já usados** | Evita código repetido quando só algumas mercadorias não têm código |
| D23 | Preço/custo gravados como **número** com 2 casas; a coluna do template já tem formato `0.00` | O Excel mostra 12,00 e o valor continua numérico |
| D24 | CSOSN → CST escolhido pelo usuário, com sugestão inicial | Cada cliente pode ter regra fiscal diferente |
| D25 | CST completado com zeros até 2 dígitos | Origem pode guardar `0` em vez de `00` |
| D26 | Os 4 templates ficam numa **biblioteca no agente** (`agent/app/modelos/`), com SHA-256 no catálogo | O usuário só escolhe qual usar; o arquivo da biblioteca é copiado, nunca alterado |
| D27 | Relacionamentos sempre `LEFT JOIN` por padrão | Nenhum registro da tabela principal é perdido por falta de dado relacionado |
| D28 | Registros multiplicados por relacionamento são **erro**, resolvido com condição fixa | Evita produto repetido na planilha (ex.: estoque por loja) |
| D29 | Sugestões (relacionamentos e campos) nunca são aplicadas sem o usuário; as por nome vêm marcadas "confirme" | Nome igual não garante a mesma informação (seção 4 da especificação) |
| D30 | Variáveis sem origem ficam em branco, exceto as que têm regra de preenchimento | Respeita "não preencher o que não foi selecionado" e as regras definidas pelo usuário |
| D31 | Mapeamentos salvos em `%APPDATA%\MigracaoMix\mapeamentos`, só configuração | Reaproveitar entre clientes do mesmo sistema sem guardar dados, senhas ou caminhos |
| D32 | "Exportar p/ Balança" pode usar o mesmo campo de "Solicitar Balança" | Quando o sistema tem a informação de balança, as duas colunas a usam |
| D33 | Nova importação começa pela **escolha do sistema de origem** (SysPDV, GDoor, EasyAssist, Outros) | Um sistema por vez, cada um com conexão e mapeamento próprios |
| D34 | SysPDV: credenciais e charset fixos **no agente**, nunca na interface | O usuário só escolhe o arquivo |
| D35 | Charset AUTO = charset padrão do banco (lido numa primeira conexão); NONE → WIN1252 | O charset não fica no cabeçalho do arquivo |
| D36 | Mapeamento padrão por sistema × template, com ligações montadas pela chave primária real | Não depender de nomes de colunas que podem variar; chaves compostas ligam por todas as colunas |
| D37 | Modo de relacionamento "só o primeiro registro" (subconsulta) | Vários códigos de barras por produto não podem repetir o produto |
| D38 | Detalhes do template (campos e regras) atrás do botão "Ver detalhes do template" | A tela fica enxuta; quem precisa entender o template abre |
| D39 | Explorador retirado do menu (código mantido) | Com o mapeamento padrão por sistema, não é necessário no fluxo atual |
| D40 | Prévia mostra **todas** as colunas do template, na ordem do template; as sem origem ficam em branco | A prévia reflete exatamente a planilha que será gerada |
| D41 | Células sem valor ficam **vazias** (nada é gravado), também na prévia | Pedido do usuário: nenhum caractere nos campos não preenchidos |
| D42 | Preço, custo e estoque com **2 casas** e arredondamento comercial; gravados como número, exibidos com vírgula | As colunas H, L e M do template já têm formato `0,00`; número permite cálculo e ordenação no Excel |
| D43 | Verificar dados (sem gravar) antes de gerar; linhas com erro gravadas por padrão, com opção de não incluir | O usuário decide com o relatório na mão |
| D44 | Células novas recebem o estilo da coluna do template | O openpyxl não aplica o estilo de coluna sozinho |
| D45 | Arquivo com data e hora no nome; gerar de novo apaga a planilha anterior da importação | Nunca sobrescrever outra geração nem acumular arquivos |
| D46 | Botão "Próximo" ao fim de cada etapa | Pedido do usuário: avançar sem procurar no menu |
| D47 | O processamento **não gera** a planilha se algum relacionamento repetir registros da tabela principal; a mensagem aponta a tabela e o máximo por registro | No primeiro teste real, PIS/COFINS dobraram os 15.538 produtos |
| D48 | "Só o primeiro registro" pode ser encadeado (tabela ligada a outra "só o primeiro"), numa única subconsulta | IMPOSTOS_FEDERAIS depende de IMPOSTOS_FEDERAIS_PRODUTOS |
| D49 | Código de barras: só números (remove letras e símbolos) e zeros à esquerda até o próximo padrão (8, 13 ou 14); sem números → vazio; mais de 14 → inconsistência | Pedido do usuário |
| D50 | Sem tela de código: a página servida pelo agente em 127.0.0.1/localhost já vem com o token de acesso (só para Host local, `no-store`); o código fica só para interface hospedada fora do agente | Pedido do usuário; mantém a API protegida contra outros sites |
| D51 | Planilha gerada com nome fixo por template: `TEMPLATE MERCADORIAS.XLSX`, `TEMPLATE CLIENTES.XLSX`, `TEMPLATE CONTAS A PAGAR.XLSX`, `TEMPLATE CONTAS A RECEBER.XLSX` (substitui `Migracao_<Banco>_<Data>.xlsx` da especificação) | Pedido do usuário |

## Decisões pendentes (premissas provisórias)

Enquanto não houver resposta, o desenvolvimento segue com as premissas abaixo.

| # | Pergunta | Premissa provisória |
|---|---|---|
| P1 | Sistema operacional dos usuários | **Resolvida:** Windows 32 ou 64 bits, Firebird 2.5 x86 → D9 |
| P2 | Bancos em uso por ERP/servidor ou arquivos avulsos? | Suportar os dois; cópia de trabalho quando o arquivo não estiver em uso |
| P3 | Volume típico por planilha | Até ~200 mil linhas com openpyxl; acima disso, avaliar plano B |
| P4 | Amostras reais (`.FDB` e templates) | **Recebidos:** `SYSPDV_SRV.FDB` e 4 templates (Mercadorias, Clientes, Contas a Pagar, Contas a Receber) |
| P6 | Obrigatoriedade das colunas de Mercadorias | **Resolvida** (D21); CEST opcional |
| P5 | Interface servida pelo agente como caminho principal | **Resolvida** → D12 |
