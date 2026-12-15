import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './auth/AuthContext';
import { AdminPage } from './pages/AdminPage';
import { ConteudosPage } from './pages/ConteudosPage';
import { DirecaoPage } from './pages/DirecaoPage';
import { EdicaoPage } from './pages/EdicaoPage';
import { LoginPage } from './pages/LoginPage';
import { PecasAfetadasPage } from './pages/PecasAfetadasPage';
import { PecasPage } from './pages/PecasPage';
import { ResumoPublicoPage } from './pages/ResumoPublicoPage';
import { SubmeterPage } from './pages/SubmeterPage';
import { VerificacaoPage } from './pages/VerificacaoPage';

const RotaPrivada: React.FC<{ children: React.ReactElement }> = ({ children }) => {
  const { utilizador, carregando } = useAuth();
  if (carregando) {
    return (
      <div className="container">
        <p className="muted">A validar sessão...</p>
      </div>
    );
  }
  if (!utilizador) {
    return <Navigate to="/login" replace />;
  }
  return children;
};

const InicioPorPerfil: React.FC = () => {
  const { utilizador } = useAuth();
  if (utilizador?.perfil === 'administrador') {
    return <Navigate to="/admin" replace />;
  }
  if (utilizador?.perfil === 'direcao') {
    return <DirecaoPage />;
  }
  return <ConteudosPage />;
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Rotas públicas sem autenticação (RF-29, RI-04) */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/publico" element={<ResumoPublicoPage modo="indice" />} />
          <Route path="/publico/conteudos/:id" element={<ResumoPublicoPage modo="conteudo" />} />
          <Route path="/publico/pecas/:id" element={<ResumoPublicoPage modo="peca" />} />

          {/* Rotas internas protegidas (RF-31) */}
          <Route
            path="/"
            element={
              <RotaPrivada>
                <InicioPorPerfil />
              </RotaPrivada>
            }
          />
          <Route
            path="/submeter"
            element={
              <RotaPrivada>
                <SubmeterPage />
              </RotaPrivada>
            }
          />
          <Route
            path="/conteudos/:id/verificar"
            element={
              <RotaPrivada>
                <VerificacaoPage />
              </RotaPrivada>
            }
          />
          <Route
            path="/conteudos/:id/editar"
            element={
              <RotaPrivada>
                <EdicaoPage />
              </RotaPrivada>
            }
          />
          <Route
            path="/conteudos/:id/afetadas"
            element={
              <RotaPrivada>
                <PecasAfetadasPage />
              </RotaPrivada>
            }
          />
          <Route
            path="/pecas"
            element={
              <RotaPrivada>
                <PecasPage />
              </RotaPrivada>
            }
          />
          <Route
            path="/admin"
            element={
              <RotaPrivada>
                <AdminPage />
              </RotaPrivada>
            }
          />
          <Route
            path="/direcao"
            element={
              <RotaPrivada>
                <DirecaoPage />
              </RotaPrivada>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
