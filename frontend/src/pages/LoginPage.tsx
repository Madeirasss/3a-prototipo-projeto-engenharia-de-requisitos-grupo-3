import React, { useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import { ArrowRight, Globe, Lock } from 'lucide-react';
import { ApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';

const CONTAS_DEMO = [
  { email: 'jornalista1@gic.pt', papel: 'Jornalista (Ana)' },
  { email: 'jornalista2@gic.pt', papel: 'Jornalista (Bruno)' },
  { email: 'editor.imagem@gic.pt', papel: 'Editor de imagem (Carla)' },
  { email: 'verificador@gic.pt', papel: 'Verificador (Diogo)' },
  { email: 'editor.resp@gic.pt', papel: 'Editor responsável (Eva)' },
  { email: 'admin@gic.pt', papel: 'Administrador (Filipe)' },
  { email: 'arquivo@gic.pt', papel: 'Arquivo (Gisela)' },
  { email: 'direcao@gic.pt', papel: 'Direção (Henrique)' },
];

export const LoginPage: React.FC = () => {
  const { entrar, utilizador, carregando: validarSessao } = useAuth();
  const [email, setEmail] = useState('jornalista1@gic.pt');
  const [password, setPassword] = useState('GicDemo2026!');
  const [erro, setErro] = useState<{ motivo: string; acao: string } | null>(null);
  const [carregando, setCarregando] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro(null);
    setCarregando(true);
    try {
      await entrar(email, password);
    } catch (err) {
      if (err instanceof ApiError) {
        setErro({ motivo: err.motivo, acao: err.acaoSugerida });
      } else {
        setErro({
          motivo: 'Não foi possível ligar ao servidor.',
          acao: 'Confirme se a API está em execução e tente novamente.',
        });
      }
    } finally {
      setCarregando(false);
    }
  };

  if (validarSessao) {
    return (
      <div className="container">
        <p className="muted">A validar sessão...</p>
      </div>
    );
  }
  if (utilizador) {
    return <Navigate to="/" replace />;
  }

  return (
    <div className="auth-shell">
      <main className="auth-panel">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            GIC
          </span>
          <span>Redação</span>
        </div>

        <div className="auth-card">
          <div className="row-wrap" style={{ marginBottom: '0.35rem' }}>
            <Lock size={18} color="var(--brand)" aria-hidden="true" />
            <h2 className="auth-card-title">Iniciar sessão</h2>
          </div>
          <p className="muted" style={{ marginTop: 0, marginBottom: '1.25rem' }}>
            Acesso reservado a contas internas. A sessão termina após 30 minutos de inatividade e
            bloqueia temporariamente após 5 tentativas falhadas.
          </p>

          {erro && (
            <div className="alert alert-danger" role="alert">
              <strong>{erro.motivo}</strong>
              {erro.acao && <div style={{ marginTop: '0.25rem' }}>{erro.acao}</div>}
            </div>
          )}

          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label htmlFor="login-email" className="form-label">
                Endereço de e-mail
              </label>
              <input
                id="login-email"
                type="email"
                className="input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="username"
              />
            </div>

            <div className="form-group">
              <label htmlFor="login-password" className="form-label">
                Palavra-passe
              </label>
              <input
                id="login-password"
                type="password"
                className="input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="current-password"
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ width: '100%', padding: '0.72rem' }}
              disabled={carregando}
            >
              {carregando ? 'A entrar...' : 'Entrar na plataforma'}
            </button>
          </form>

          <details style={{ marginTop: '1.35rem', borderTop: '1px solid var(--border)', paddingTop: '1rem' }}>
            <summary style={{ cursor: 'pointer', fontWeight: 600, fontSize: '0.86rem', color: 'var(--text-secondary)' }}>
              Contas de demonstração (preenchimento rápido)
            </summary>
            <p className="muted" style={{ margin: '0.5rem 0 0.7rem' }}>
              Palavra-passe comum: <code>GicDemo2026!</code>
            </p>
            <div className="row-wrap">
              {CONTAS_DEMO.map((conta) => (
                <button
                  key={conta.email}
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => {
                    setEmail(conta.email);
                    setPassword('GicDemo2026!');
                  }}
                >
                  {conta.papel}
                </button>
              ))}
            </div>
          </details>
        </div>
      </main>

      <section className="auth-hero">
        <div>
          <h1 className="auth-hero-title">Bem-vindo.</h1>
          <p className="auth-hero-copy">
            Origem clara, da captação à publicação. Acompanhe o percurso de imagens e vídeos na
            redação, detete conteúdo gerado por IA em servidor local e proteja fontes confidenciais
            sem guardar identidades reais.
          </p>
        </div>

        <div className="row-wrap">
          <Link to="/publico" className="btn btn-ghost-light">
            <Globe size={16} aria-hidden="true" />
            Consulta pública sem conta
            <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </div>
      </section>
    </div>
  );
};
