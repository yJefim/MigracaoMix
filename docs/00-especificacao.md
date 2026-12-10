# PROJETO: SISTEMA WEB DE MIGRAÇÃO DE DADOS FIREBIRD PARA EXCEL

## 1. OBJETIVO DO PROJETO

Desenvolver uma aplicação web para extração de dados de bancos de dados Firebird e preenchimento automatizado de planilhas Excel previamente existentes (templates de importação).

O objetivo é permitir que o usuário conecte um banco Firebird, visualize sua estrutura, selecione tabelas e campos específicos, associe esses campos às colunas de um template Excel e gere uma nova planilha preenchida com os dados extraídos.

A aplicação deverá ser intuitiva, organizada, segura e preparada para trabalhar com diferentes bancos de dados e diferentes templates.

## 2. ARQUITETURA E TECNOLOGIAS

Desenvolver uma aplicação com arquitetura híbrida:

**Frontend:**
- React.
- Interface responsiva.
- Design moderno e profissional.
- Comunicação com backend por API.

**Backend:**
- Python.
- FastAPI.
- Processamento de consultas SQL.
- Processamento de planilhas Excel.
- Gerenciamento das sessões de importação.

**Banco de dados:**
- Firebird 2.5 como primeira versão de compatibilidade.
- Preparar arquitetura para futuras versões do Firebird.

**Bibliotecas:**
- FDB para conexão com Firebird 2.5, após validação de compatibilidade.
- OpenPyXL para manipulação de arquivos Excel.
- Pandas somente quando necessário para tratamento de dados.

**Arquitetura de conexão:**
- A aplicação deverá possuir um agente local responsável pela comunicação com os arquivos Firebird presentes no computador do usuário.
- O frontend poderá ser hospedado na internet.
- O agente local deverá se comunicar com a interface de maneira segura.
- Não depender de envio integral do banco de dados para a nuvem.
- Não expor portas ou credenciais do Firebird publicamente.

A arquitetura deverá permitir futuramente acesso remoto seguro ao agente local.

## 3. CONEXÃO COM O FIREBIRD

Criar uma tela de conexão com banco de dados contendo:

- Botão para selecionar arquivo .FDB.
- Explorador de arquivos do sistema operacional.
- Campo para usuário.
- Campo para senha.
- Campo opcional para configuração de charset.
- Botão para testar conexão.
- Indicador de conexão estabelecida ou erro.
- Identificação do arquivo conectado.

O usuário deverá poder desconectar o banco atual e selecionar outro arquivo sem precisar reiniciar a aplicação.

A conexão deverá utilizar transações somente para leitura.

**REGRA ABSOLUTA:** A aplicação não poderá executar INSERT, UPDATE, DELETE, ALTER, DROP, CREATE ou qualquer operação que modifique o banco de origem.

Utilizar consultas SELECT e leitura dos metadados do Firebird.

## 4. EXPLORADOR DO BANCO

Após estabelecer a conexão, disponibilizar um explorador de estrutura do banco.

O sistema deverá identificar:

- Tabelas.
- Colunas.
- Tipos de dados.
- Chaves primárias.
- Chaves estrangeiras.
- Relacionamentos identificáveis.
- Views, quando aplicável.

Permitir selecionar uma tabela e visualizar suas colunas.

Permitir selecionar múltiplas tabelas para compor uma consulta.

O sistema poderá sugerir relacionamentos automaticamente, mas deverá permitir que o usuário revise e configure manualmente os relacionamentos antes da execução.

Não presumir que todas as tabelas possuem relacionamentos simples ou que nomes de colunas iguais representam necessariamente a mesma informação.

## 5. GERENCIAMENTO DO TEMPLATE EXCEL

A aplicação deverá permitir importar uma planilha Excel original (.xlsx).

Após o carregamento, identificar automaticamente:

- Nome das abas.
- Cabeçalhos.
- Colunas existentes.
- Posição dos cabeçalhos.
- Estrutura da planilha.

O usuário deverá escolher qual aba deseja configurar.

O template poderá possuir múltiplas abas e cada aba deverá permitir seu próprio mapeamento.

### REGRA CRÍTICA: PRESERVAÇÃO DO TEMPLATE

O arquivo original jamais poderá ser alterado.

O sistema deverá trabalhar exclusivamente com cópias temporárias do template.

Todas as características da planilha deverão ser preservadas sempre que tecnicamente possível:

- Formatação.
- Cores.
- Fontes.
- Bordas.
- Larguras das colunas.
- Alturas das linhas.
- Fórmulas.
- Validações.
- Abas.
- Cabeçalhos.
- Estrutura original.

Nunca substituir ou sobrescrever o template original.

## 6. MAPEAMENTO DOS CAMPOS

Criar uma interface visual para associar as colunas do template aos campos disponíveis no Firebird.

O fluxo deverá funcionar assim:

1. O usuário escolhe uma aba do template.
2. O sistema apresenta suas colunas.
3. O usuário seleciona quais colunas deseja preencher.
4. Para cada coluna selecionada, escolhe a tabela e o campo correspondente no Firebird.
5. Quando necessário, configura relacionamentos entre tabelas.
6. O sistema valida o mapeamento.
7. O usuário pode visualizar uma amostra dos registros antes da importação.

Permitir:

- Campos obrigatórios.
- Campos opcionais.
- Valores fixos.
- Campos sem preenchimento.
- Conversões de tipos de dados.
- Tratamento de valores nulos.
- Formatação de datas e números.
- Regras personalizadas de transformação.

O sistema deverá alertar quando uma coluna obrigatória do template não possuir um campo associado.

Não preencher colunas que não foram selecionadas pelo usuário.

## 7. CONSULTA E EXTRAÇÃO DOS DADOS

Com base no mapeamento definido, gerar consultas SQL de leitura.

As consultas deverão:

- Buscar somente os campos selecionados.
- Utilizar os relacionamentos configurados.
- Evitar duplicação indevida de registros.
- Permitir processamento de grandes volumes de dados em lotes.
- Preservar os tipos de dados sempre que possível.
- Tratar caracteres especiais e diferentes charsets.

Antes de gerar a planilha, exibir:

- Quantidade estimada de registros, quando possível.
- Quantidade de registros encontrados.
- Campos selecionados.
- Possíveis inconsistências.

Não carregar desnecessariamente todo o banco na memória.

## 8. GERAÇÃO DA PLANILHA

Após a confirmação do usuário:

1. Criar uma cópia temporária do template original.
2. Executar as consultas configuradas.
3. Inserir os registros nas colunas correspondentes.
4. Preservar a estrutura original.
5. Validar o arquivo gerado.
6. Disponibilizar o download.

O nome do arquivo poderá seguir o padrão:

Migracao_NomeDoBanco_Data.xlsx

A planilha gerada deverá ser independente do template original.

Não sobrescrever arquivos originais ou outras importações.

## 9. GERENCIAMENTO DAS SESSÕES E LIMPEZA

Cada importação deverá ser considerada uma operação independente.

Ao iniciar uma nova importação:

- Criar uma sessão nova.
- Desconectar qualquer banco anterior.
- Limpar os dados temporários da operação anterior.
- Não reutilizar registros de bancos anteriores.
- Não misturar dados de diferentes bancos.

Após a conclusão e disponibilização do arquivo:

- Limpar os registros temporários.
- Encerrar as conexões com o Firebird.
- Liberar a memória utilizada.
- Remover arquivos intermediários.
- Limpar os dados da sessão.

Não manter histórico de dados extraídos.

O sistema poderá manter configurações de mapeamento reutilizáveis, desde que armazenadas separadamente dos dados importados e sem informações confidenciais.

Implementar também limpeza automática de sessões abandonadas.

## 10. SEGURANÇA

Implementar:

- Acesso somente para leitura ao Firebird.
- Proteção de credenciais.
- Validação dos arquivos recebidos.
- Proteção contra execução de comandos SQL não autorizados.
- Isolamento entre sessões.
- Controle de acesso ao agente local.
- Comunicação segura entre frontend e agente.
- Limpeza de arquivos temporários.
- Tratamento adequado de erros.

Nunca registrar senhas ou dados pessoais dos clientes nos logs.

## 11. INTERFACE DO USUÁRIO

Criar uma interface profissional, simples e intuitiva.

Estrutura sugerida:

**Dashboard**
- Nova importação.
- Template configurado.
- Status da conexão.
- Informações da operação atual.

**Conexão**
- Selecionar banco Firebird.
- Informar credenciais.
- Testar conexão.

**Explorador**
- Listagem de tabelas.
- Visualização de campos.
- Tipos de dados.

**Template**
- Carregar planilha.
- Visualizar abas e colunas.

**Mapeamento**
- Associar campos Firebird às colunas Excel.
- Configurar relacionamentos.
- Visualizar dados.

**Processamento**
- Executar extração.
- Exibir progresso.
- Apresentar erros e inconsistências.

**Resultado**
- Informar quantidade de registros processados.
- Disponibilizar download.
- Permitir iniciar uma nova importação.

## 12. REGRAS DE DESENVOLVIMENTO

Desenvolver o projeto de maneira modular, organizada e escalável.

Separar frontend, backend, conexão Firebird, processamento de Excel e gerenciamento de sessões.

Criar componentes reutilizáveis.

Documentar funções e serviços importantes.

Implementar tratamento de exceções.

Não utilizar dados fictícios na implementação final.

Não simular conexão com Firebird quando a conexão real estiver disponível.

Não implementar funcionalidades que alterem os bancos de origem ou os templates originais.

## 13. ESTRATÉGIA DE IMPLEMENTAÇÃO

Não desenvolver todas as funcionalidades simultaneamente.

Trabalhar por etapas:

FASE 1 — Estrutura inicial do projeto e interface.

FASE 2 — Agente local e conexão real com Firebird 2.5.

FASE 3 — Exploração de tabelas e campos.

FASE 4 — Importação e leitura do template Excel.

FASE 5 — Mapeamento de campos e relacionamentos.

FASE 6 — Extração dos dados e geração da planilha.

FASE 7 — Limpeza de sessões, segurança e testes.

FASE 8 — Publicação e acesso remoto.

Ao finalizar cada fase:
- Apresentar o que foi desenvolvido.
- Informar os arquivos criados ou modificados.
- Executar testes.
- Apresentar eventuais limitações.
- Aguardar validação antes de avançar para a próxima fase.

## 14. PRIMEIRA TAREFA

Neste primeiro momento, NÃO comece a desenvolver todas as funcionalidades.

Primeiro, analise a arquitetura proposta e apresente:

1. A arquitetura técnica recomendada.
2. A estrutura de pastas do projeto.
3. As tecnologias e dependências necessárias.
4. A estratégia de conexão local com Firebird 2.5.
5. A estratégia para trabalhar com templates Excel sem modificá-los.
6. Os riscos técnicos e limitações.
7. O planejamento detalhado de cada fase.

Não gere imagens nesta etapa.

Aguarde minha aprovação do planejamento antes de iniciar a implementação.

**OBJETIVO FINAL:** Ter uma aplicação web capaz de conectar a diferentes bancos Firebird, permitir o mapeamento personalizado de campos e gerar planilhas Excel preenchidas a partir de templates originais, sem alterar os bancos ou os arquivos modelo.