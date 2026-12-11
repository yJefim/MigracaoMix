import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { PairingScreen } from '../features/pairing/PairingScreen';
import { DashboardPage } from '../pages/DashboardPage';
import { ConexaoPage } from '../pages/ConexaoPage';
import { ExploradorPage } from '../pages/ExploradorPage';
import { TemplatePage } from '../pages/TemplatePage';
import { MapeamentoPage } from '../pages/MapeamentoPage';
import { ProcessamentoPage } from '../pages/ProcessamentoPage';
import { ResultadoPage } from '../pages/ResultadoPage';
import { useAppStore } from '../store/app';
import { Layout } from './Layout';

export function App() {
  const token = useAppStore((s) => s.token);
  if (!token) return <PairingScreen />;

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="conexao" element={<ConexaoPage />} />
          <Route path="explorador" element={<ExploradorPage />} />
          <Route path="template" element={<TemplatePage />} />
          <Route path="mapeamento" element={<MapeamentoPage />} />
          <Route path="processamento" element={<ProcessamentoPage />} />
          <Route path="resultado" element={<ResultadoPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
