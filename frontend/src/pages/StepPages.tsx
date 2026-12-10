/**
 * Telas das etapas do assistente. Na Fase 1 todas informam que ainda não estão
 * disponíveis; cada fase seguinte substitui a sua tela pela implementação real.
 */
import { StepUnavailable } from '../components/StepUnavailable';

export const ConexaoPage = () => (
  <StepUnavailable
    step="conexao"
    title="Conexão"
    description="Selecione o arquivo .FDB e informe as credenciais do Firebird."
    planned={[
      'Selecionar o arquivo .FDB pelo explorador de arquivos do sistema',
      'Informar usuário, senha e charset (opcional)',
      'Testar a conexão e ver o arquivo conectado',
      'Desconectar e trocar de banco sem reiniciar',
      'Acesso sempre somente leitura',
    ]}
  />
);

export const ExploradorPage = () => (
  <StepUnavailable
    step="explorador"
    title="Explorador"
    description="Estrutura do banco conectado."
    planned={[
      'Listar tabelas e views',
      'Ver colunas, tipos, chaves primárias e estrangeiras',
      'Ver amostra de registros para conferir acentuação',
    ]}
  />
);

export const TemplatePage = () => (
  <StepUnavailable
    step="template"
    title="Template"
    description="Planilha Excel modelo (.xlsx). O arquivo original nunca é alterado."
    planned={[
      'Carregar a planilha modelo',
      'Ver abas, cabeçalhos e colunas',
      'Avisar sobre recursos da planilha que podem não ser preservados',
    ]}
  />
);

export const MapeamentoPage = () => (
  <StepUnavailable
    step="mapeamento"
    title="Mapeamento"
    description="Associe as colunas do template aos campos do Firebird."
    planned={[
      'Escolher a aba e as colunas a preencher',
      'Associar cada coluna a um campo, valor fixo ou vazio',
      'Configurar relacionamentos entre tabelas',
      'Definir conversões, nulos e formatos',
      'Ver uma prévia dos registros',
    ]}
  />
);

export const ProcessamentoPage = () => (
  <StepUnavailable
    step="processamento"
    title="Processamento"
    description="Extração dos dados e geração da planilha."
    planned={['Resumo antes de gerar', 'Progresso em tempo real', 'Erros e inconsistências encontrados']}
  />
);

export const ResultadoPage = () => (
  <StepUnavailable
    step="resultado"
    title="Resultado"
    description="Planilha gerada."
    planned={['Quantidade de registros processados', 'Download do arquivo', 'Iniciar nova importação']}
  />
);
