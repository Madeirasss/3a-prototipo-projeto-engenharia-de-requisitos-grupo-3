import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AlertTriangle, ArrowLeft, Ban, CheckCircle2, Globe } from 'lucide-react';
import { api, ApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { formatarData } from '../components/Badges';
import type { ResumoPublicoConteudo, ResumoPublicoPeca } from '../types/api';

/**
 * Portal público de consulta de origem sem conta nem registo do leitor (RF-29, RF-30, RI-04, RNF-14).
 */
export const ResumoPublicoPage: React.FC<{ modo: 'indice' | 'conteudo' | 'peca' }> = ({ modo }) => {
  const { id } = useParams<{ id: string }>();
  const { utilizador } = useAuth();
  const [resumoConteudo, setResumoConteudo] = useState<ResumoPublicoConteudo | null>(null);
  const [resumoPeca, setResumoPeca] = useState<ResumoPublicoPeca | null>(null);
  const [pecasPublicas, setPecasPublicas] = useState<ResumoPublicoPeca[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  useEffect(() => {
    setCarregando(true);
    setErro(null);
    if (modo === 'conteudo' && id) {
      api
        .obterResumoPublicoConteudo(id)
        .then(setResumoConteudo)
        .catch((err) => setErro(err instanceof ApiError ? err.motivo : 'Conteúdo não encontrado.'))
        .finally(() => setCarregando(false));
    } else if (modo === 'peca' && id) {
      api
        .obterResumoPublicoPeca(id)
        .then(setResumoPeca)
        .catch((err) => setErro(err instanceof ApiError ? err.motivo : 'Peça não encontrada.'))
        .finally(() => setCarregando(false));
    } else {
      api
        .listarPecasPublicas()
        .then(setPecasPublicas)
        .catch(() => setErro('Não foi possível carregar as publicações verificadas.'))
        .finally(() => setCarregando(false));
    }
  }, [modo, id]);

  const renderCartaoConteudo = (c: ResumoPublicoConteudo) => {
    if (c.estado_publico === 'retirado') {
      return (
        <article key={c.conteudo_id} className="card" aria-label="Conteúdo retirado">
          <div className="public-seal badge-danger" role="status">
            <Ban size={19} aria-hidden="true" />
            Conteúdo retirado pela redação
          </div>
          <p style={{ fontSize: '1rem', marginTop: '0.9rem' }}>{c.mensagem_estado}</p>
          <p className="muted" style={{ marginBottom: 0 }}>
            Organização responsável: <strong>{c.organizacao_responsavel}</strong>
          </p>
        </article>
      );
    }

    if (c.estado_publico === 'nao_verificado') {
      return (
        <article key={c.conteudo_id} className="card" aria-label="Origem não verificada">
          <div className="public-seal badge-warn" role="status">
            <AlertTriangle size={19} aria-hidden="true" />
            Origem não verificada
          </div>
          <p style={{ fontSize: '1rem', marginTop: '0.9rem' }}>{c.mensagem_estado}</p>
          <p className="muted" style={{ marginBottom: 0 }}>
            Organização responsável: <strong>{c.organizacao_responsavel}</strong>
          </p>
        </article>
      );
    }

    return (
      <article key={c.conteudo_id} className="card" aria-label="Resumo público de origem">
        <div className="public-seal badge-success" role="status">
          <CheckCircle2 size={19} aria-hidden="true" />
          Origem verificada pela redação
        </div>

        {c.titulo && <h2 style={{ margin: '1rem 0 0.75rem', fontSize: '1.22rem' }}>{c.titulo}</h2>}

        <dl className="spec-list">
          <div className="spec-row">
            <dt>Origem do material</dt>
            <dd style={{ fontSize: '1rem' }}>{c.origem_geral}</dd>
          </div>

          <div className="spec-row">
            <dt>Indicação de Inteligência Artificial</dt>
            <dd style={{ fontWeight: 700, fontSize: '1rem' }}>{c.indicacao_ia}</dd>
          </div>

          <div className="spec-row">
            <dt>Alterações editoriais</dt>
            <dd>
              <ul style={{ margin: '0.2rem 0 0', paddingLeft: '1.2rem' }}>
                {c.operacoes_gerais.map((op) => (
                  <li key={op}>{op}</li>
                ))}
              </ul>
            </dd>
          </div>

          {c.regiao_geral && (
            <div className="spec-row">
              <dt>Região geral</dt>
              <dd>{c.regiao_geral}</dd>
            </div>
          )}

          <div className="spec-row">
            <dt>Organização responsável</dt>
            <dd>
              <strong>{c.organizacao_responsavel}</strong> (publicado em{' '}
              {formatarData(c.publicado_em)})
            </dd>
          </div>
        </dl>

        <p className="muted" style={{ marginTop: '1rem', marginBottom: 0 }}>
          Para proteger fontes e pessoas retratadas, este resumo nunca apresenta identidades,
          pseudónimos nem localizações exatas.
        </p>
      </article>
    );
  };

  return (
    <div style={{ minHeight: '100vh' }}>
      <a href="#main-publico" className="skip-link">
        Saltar para a informação de origem
      </a>
      <header className="public-header">
        <div className="container-narrow" style={{ padding: 0 }}>
          <div className="row-between">
            <Link to="/publico" className="brand">
              <span className="brand-mark" aria-hidden="true">
                GIC
              </span>
              <span>Transparência de Conteúdos</span>
            </Link>
            <Link to={utilizador ? '/' : '/login'} className="btn btn-ghost-light">
              {utilizador ? 'Voltar à área interna' : 'Área da redação'}
            </Link>
          </div>
          <p style={{ margin: '0.55rem 0 0', color: '#cbd5e1', fontSize: '0.92rem' }}>
            Consulta pública gratuita de origem e verificação editorial, sem necessidade de conta.
          </p>
        </div>
      </header>

      <main id="main-publico" className="container-narrow animate-in">
        {carregando ? (
          <div>
            <div className="skeleton" style={{ height: 150 }} />
            <div className="skeleton" style={{ height: 150 }} />
          </div>
        ) : erro ? (
          <div className="alert alert-danger" role="alert">
            {erro}
          </div>
        ) : modo === 'conteudo' && resumoConteudo ? (
          <>
            <Link to="/publico" className="back-link">
              <ArrowLeft size={15} aria-hidden="true" />
              Todas as peças publicadas
            </Link>
            <h1 className="page-title" style={{ marginBottom: '1rem' }}>
              Resumo público de origem
            </h1>
            {renderCartaoConteudo(resumoConteudo)}
          </>
        ) : modo === 'peca' && resumoPeca ? (
          <>
            <Link to="/publico" className="back-link">
              <ArrowLeft size={15} aria-hidden="true" />
              Todas as peças publicadas
            </Link>
            <h1 className="page-title">{resumoPeca.titulo}</h1>
            <p className="page-subtitle" style={{ marginBottom: '1.15rem' }}>
              {resumoPeca.organizacao_responsavel}
            </p>
            {resumoPeca.conteudos.map((c) => renderCartaoConteudo(c))}
          </>
        ) : (
          <>
            <div className="page-header">
              <div>
                <h1 className="page-title">Peças publicadas com origem verificada</h1>
                <p className="page-subtitle">
                  Abra qualquer publicação para confirmar a proveniência das imagens e vídeos
                  utilizados.
                </p>
              </div>
            </div>
            {pecasPublicas.length === 0 ? (
              <div className="card empty-state">
                <div className="empty-state-icon">
                  <Globe size={24} aria-hidden="true" />
                </div>
                <p style={{ margin: 0, fontWeight: 600 }}>
                  Ainda não existem peças publicadas disponíveis.
                </p>
              </div>
            ) : (
              pecasPublicas.map((p) => (
                <article key={p.peca_id} className="card card-interactive">
                  <div className="row-between">
                    <div>
                      <h2 style={{ margin: 0, fontSize: '1.12rem', fontWeight: 700 }}>{p.titulo}</h2>
                      <div className="muted" style={{ marginTop: '0.2rem' }}>
                        {p.organizacao_responsavel}. Publicada em {formatarData(p.publicado_em)}
                      </div>
                    </div>
                    <Link to={`/publico/pecas/${p.peca_id}`} className="btn btn-primary btn-sm">
                      Ver origem ({p.conteudos.length})
                    </Link>
                  </div>
                </article>
              ))
            )}
          </>
        )}
      </main>
    </div>
  );
};
