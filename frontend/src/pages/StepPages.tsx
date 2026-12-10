/**
 * Telas das etapas ainda não implementadas. Cada fase substitui a sua tela pela
 * implementação real (a Conexão já está em ConexaoPage.tsx).
 */
import { StepUnavailable } from '../components/StepUnavailable';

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
