import React, { useCallback, useEffect, useState } from 'react';
import {
  BarChart3,
  CheckCircle2,
  Clock,
  Globe,
  Lock,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { api, ApiError } from '../api/client';
import { formatarData } from '../components/Badges';
import { Layout } from '../components/Layout';
import type { IndicadoresDirecao } from '../types/api';

export const DirecaoPage: React.FC = () => {
  const [periodoDias, setPeriodoDias] = useState(30);
  const [dados, setDados] = useState<IndicadoresDirecao | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  const carregar = useCallback(async () => {
    setCarregando(true);
    setErro(null);
    try {
      setDados(await api.obterIndicadoresDirecao(periodoDias));
    } catch (err) {
      if (err instanceof ApiError) {
        setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
      } else {
        setErro('Não foi possível carregar os indicadores agregados.');
      }
    } finally {
      setCarregando(false);
    }
  }, [periodoDias]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  return (
    <Layout>
      <div className="page-header">
        <div>
          <h1 className="page-title">Indicadores de adoção e desempenho</h1>
          <p className="page-subtitle">
            Métricas agregadas da redação, sem exposição de ficheiros individuais nem dados de
            fontes.
          </p>
        </div>
        <div className="row-wrap">
          <div className="form-group" style={{ marginBottom: 0 }}>
            <label htmlFor="periodo-indicadores" className="form-label">
              Período
            </label>
            <select
              id="periodo-indicadores"
              className="select"
              value={periodoDias}
              onChange={(event) => setPeriodoDias(Number(event.target.value))}
            >
              <option value={30}>Últimos 30 dias</option>
              <option value={90}>Últimos 90 dias</option>
              <option value={365}>Últimos 12 meses</option>
            </select>
          </div>
          <Link to="/publico" className="btn btn-secondary">
            <Globe size={15} aria-hidden="true" />
            Portal público
          </Link>
          <button type="button" className="btn btn-primary" onClick={() => void carregar()}>
            <RefreshCw size={15} aria-hidden="true" />
            Atualizar
          </button>
        </div>
      </div>

      {erro && (
        <div className="alert alert-danger" role="alert">
          {erro}
        </div>
      )}

      {carregando ? (
        <div className="stats-grid" role="status" aria-label="A carregar indicadores">
          <div className="skeleton" />
          <div className="skeleton" />
          <div className="skeleton" />
          <div className="skeleton" />
        </div>
      ) : (
        dados && (
          <>
            <p className="muted">
              Período: {formatarData(dados.desde)} – {formatarData(dados.ate)}
            </p>
            <div className="direction-stats-grid">
              <article className="stat-card" style={{ cursor: 'default' }}>
                <span className="stat-label">Submissões no período</span>
                <strong className="stat-value">{dados.conteudos.total_submissoes}</strong>
                <span className="muted" style={{ fontSize: '0.82rem' }}>
                  Conteúdos submetidos
                </span>
              </article>

              <article className="stat-card" style={{ cursor: 'default' }}>
                <span className="stat-label">
                  Adoção em peças publicadas (meta ≥ {dados.adocao.meta_adocao_pct}%)
                </span>
                <strong
                  className="stat-value"
                  style={{ color: dados.adocao.cumpre_meta_adocao ? '#059669' : '#b45309' }}
                >
                  {dados.adocao.percentagem_adocao}%
                </strong>
                <span className="muted" style={{ fontSize: '0.82rem' }}>
                  {dados.adocao.pecas_publicadas_com_origem} de {dados.adocao.pecas_publicadas}{' '}
                  peça(s) publicada(s) com origem registada
                </span>
              </article>

              <article className="stat-card" style={{ cursor: 'default' }}>
                <span className="stat-label">
                  Tempo médio de verificação (meta ≤ {dados.desempenho.meta_verificacao_minutos} min)
                </span>
                <strong
                  className="stat-value"
                  style={{
                    color:
                      dados.desempenho.cumpre_meta_verificacao === false ? '#be123c' : '#059669',
                  }}
                >
                  {dados.desempenho.tempo_medio_verificacao_minutos !== null
                    ? `${dados.desempenho.tempo_medio_verificacao_minutos} min`
                    : 'Sem amostras'}
                </strong>
                <span className="muted" style={{ fontSize: '0.82rem' }}>
                  {dados.desempenho.total_verificacoes_medidas} verificação(ões) medida(s)
                </span>
              </article>

              <article className="stat-card" style={{ cursor: 'default' }}>
                <span className="stat-label">Tempo médio da análise local por IA</span>
                <strong className="stat-value">
                  {dados.desempenho.tempo_medio_analise_ia_ms !== null
                    ? `${dados.desempenho.tempo_medio_analise_ia_ms} ms`
                    : 'Sem dados'}
                </strong>
                <span className="muted" style={{ fontSize: '0.82rem' }}>
                  {dados.desempenho.total_analises_ia} análise(s) local(is)
                </span>
              </article>

              <article className="stat-card" style={{ cursor: 'default' }}>
                <span className="stat-label">Submissão à publicação</span>
                <strong className="stat-value">
                  {dados.desempenho.tempo_medio_submissao_publicacao_horas !== null
                    ? `${dados.desempenho.tempo_medio_submissao_publicacao_horas} h`
                    : 'Sem amostras'}
                </strong>
                <span className="muted" style={{ fontSize: '0.82rem' }}>
                  Tempo médio até publicação
                </span>
              </article>

              <article className="stat-card" style={{ cursor: 'default' }}>
                <span className="stat-label">Conteúdos sob rastreabilidade</span>
                <strong className="stat-value">{dados.conteudos.total}</strong>
                <span className="muted" style={{ fontSize: '0.82rem' }}>
                  {dados.conteudos.suspeitos} suspeito(s) · {dados.conteudos.bloqueados}{' '}
                  bloqueado(s)
                </span>
              </article>
            </div>

            <div className="grid-2">
              <section className="card" aria-label="Metas de negócio">
                <h2 className="card-title">
                  <CheckCircle2 size={18} color="#059669" aria-hidden="true" />
                  Cumprimento das metas estratégicas
                </h2>
                <div style={{ marginBottom: '1rem' }}>
                  <div className="row-between" style={{ marginBottom: '0.35rem' }}>
                    <strong>Taxa de adoção do registo de origem (RNG-07)</strong>
                    <span>{dados.adocao.percentagem_adocao}% / 90%</span>
                  </div>
                  <div
                    className="prob-bar-track"
                    role="progressbar"
                    aria-label="Taxa de adoção do registo de origem"
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={Math.min(100, dados.adocao.percentagem_adocao)}
                  >
                    <div
                      className="prob-bar-fill"
                      style={{
                        width: `${Math.min(100, dados.adocao.percentagem_adocao)}%`,
                        background: dados.adocao.cumpre_meta_adocao ? '#287459' : '#a76b24',
                      }}
                    />
                  </div>
                </div>
                <dl className="spec-list">
                  <div className="spec-row">
                    <dt>Total de peças editoriais</dt>
                    <dd>
                      {dados.adocao.total_pecas} ({dados.adocao.pecas_publicadas} publicadas,{' '}
                      {dados.adocao.pecas_rascunho} em rascunho)
                    </dd>
                  </div>
                  <div className="spec-row">
                    <dt>Meta de identificação de peças afetadas (RNF-01)</dt>
                    <dd>
                      <Clock size={14} aria-hidden="true" style={{ verticalAlign: 'middle' }} /> ≤{' '}
                      {dados.desempenho.meta_rastreio_segundos} segundos
                    </dd>
                  </div>
                  <div className="spec-row">
                    <dt>Conteúdos ligados a fontes confidenciais</dt>
                    <dd>{dados.conteudos.com_fonte_confidencial} (contagem agregada)</dd>
                  </div>
                  <div className="spec-row">
                    <dt>Originais protegidos em cofre cifrado</dt>
                    <dd>
                      <Lock size={14} aria-hidden="true" style={{ verticalAlign: 'middle' }} />{' '}
                      {dados.conteudos.em_cofre_sensivel}
                    </dd>
                  </div>
                </dl>
              </section>

              <section className="card" aria-label="Distribuição por estado">
                <h2 className="card-title">
                  <BarChart3 size={18} color="#4f46e5" aria-hidden="true" />
                  Distribuição agregada por estado
                </h2>
                {dados.conteudos.distribuicao_por_estado.length === 0 ? (
                  <p className="muted" style={{ margin: 0 }}>
                    Sem conteúdos registados.
                  </p>
                ) : (
                  <div className="table-wrap">
                    <table className="table">
                      <thead>
                        <tr>
                          <th>Estado</th>
                          <th>Quantidade</th>
                        </tr>
                      </thead>
                      <tbody>
                        {dados.conteudos.distribuicao_por_estado.map((item) => (
                          <tr key={item.estado}>
                            <td>{item.estado}</td>
                            <td>
                              <strong>{item.total}</strong>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <div className="alert alert-info" style={{ marginTop: '0.85rem', marginBottom: 0 }}>
                  <ShieldCheck size={15} aria-hidden="true" style={{ verticalAlign: 'middle' }} />{' '}
                  <strong>Menor privilégio ativo:</strong> painel atualizado em{' '}
                  {formatarData(dados.gerado_em)} sem acesso a ficheiros nem pseudónimos de fontes.
                </div>
              </section>
            </div>
          </>
        )
      )}
    </Layout>
  );
};
