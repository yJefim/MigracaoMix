/**
 * Telas das etapas ainda não implementadas. Cada fase substitui a sua tela pela
 * implementação real (Conexão, Explorador, Template e Mapeamento já têm arquivos próprios).
 */
import { StepUnavailable } from '../components/StepUnavailable';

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
