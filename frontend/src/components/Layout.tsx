import React from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { LogOut } from 'lucide-react';
import { useAuth } from '../auth/AuthContext';
import { formatarPerfil, iniciaisNome } from './Badges';

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { utilizador, sair } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await sair();
    navigate('/login');
  };

  return (
    <div>
      <a href="#conteudo-principal" className="skip-link">
        Saltar para o conteúdo principal
      </a>
      <header className="topbar">
        <div className="topbar-inner">
          <Link to="/" className="brand">
            <span className="brand-mark" aria-hidden="true">
              GIC
            </span>
            <span>Redação</span>
          </Link>

          {utilizador && (
            <nav className="nav-links" aria-label="Navegação principal">
              {utilizador.perfil !== 'administrador' && (
                <NavLink
                  to="/"
                  end
                  className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                >
                  {utilizador.perfil === 'direcao' ? 'Indicadores' : 'Conteúdos'}
                </NavLink>
              )}
              {utilizador.perfil === 'fornecedor' && (
                <NavLink
                  to="/submeter"
                  className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                >
                  Nova submissão
                </NavLink>
              )}
              {(utilizador.perfil === 'editor_responsavel' ||
                utilizador.perfil === 'verificador' ||
                utilizador.perfil === 'fornecedor' ||
                utilizador.perfil === 'arquivo') && (
                <NavLink
                  to="/pecas"
                  className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                >
                  Peças
                </NavLink>
              )}
              {utilizador.perfil === 'administrador' && (
                <NavLink
                  to="/admin"
                  className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
                >
                  Administração
                </NavLink>
              )}
              <NavLink
                to="/publico"
                className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}
              >
                Portal público
              </NavLink>
            </nav>
          )}

          {utilizador && (
            <div className="user-pill">
              <span className="user-avatar" aria-hidden="true">
                {iniciaisNome(utilizador.nome)}
              </span>
              <div className="user-meta">
                <span className="user-name">{utilizador.nome.split('(')[0].trim()}</span>
                <span className="user-role">{formatarPerfil(utilizador.perfil)}</span>
              </div>
              <button type="button" className="btn btn-ghost-light" onClick={handleLogout}>
                <LogOut size={14} aria-hidden="true" />
                Sair
              </button>
            </div>
          )}
        </div>
      </header>

      <main id="conteudo-principal" className="container animate-in">
        {children}
      </main>
    </div>
  );
};
