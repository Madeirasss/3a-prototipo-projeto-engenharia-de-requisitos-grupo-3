import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Clock, GitBranch, RotateCcw, ShieldAlert } from 'lucide-react';
import { api, ApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { BadgeEstado, BadgeSuspeito, formatarData } from '../components/Badges';
import { Layout } from '../components/Layout';
import { ModalInvalidacao } from '../components/ModalInvalidacao';
import type { ConteudoDetalhe, PecasAfetadasResponse } from '../types/api';

export const PecasAfetadasPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { utilizador } = useAuth();
  const [conteudo, setConteudo] = useState<ConteudoDetalhe | null>(null);
  const [impacto, setImpacto] = useState<PecasAfetadasResponse | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [modalAberto, setModalAberto] = useState(false);
  const [invalidando, setInvalidando] = useState(false);
  const [justificacaoReabertura, setJustificacaoReabertura] = useState('');
  const [reabrindo, setReabrindo] = useState(false);

  const carregar = useCallback(async () => {
    if (!id) return;
    setCarregando(true);
    setErro(null);
    try {
      const [det, imp] = await Promise.all([api.obterConteudo(id), api.obterPecasAfetadas(id)]);
      setConteudo(det);
      setImpacto(imp);
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    } finally {
      setCarregando(false);
    }
  }, [id]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const handleInvalidar = async (motivo: string) => {
    if (!id) return;
    setInvalidando(true);
    setErro(null);
    try {
      const res = await api.invalidarConteudo(id, motivo, true);
      setModalAberto(false);
      setMensagem(res.mensagem);
      setImpacto(res.impacto);
      const det = await api.obterConteudo(id);
      setConteudo(det);
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    } finally {
      setInvalidando(false);
    }
  };

  const handleReabrir = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id) return;
    if (justificacaoReabertura.trim().length < 5) {
      setErro('Indique a justificação da correção com pelo menos 5 caracteres.');
      return;
    }
    setReabrindo(true);
    setErro(null);
    setMensagem(null);
    try {
      await api.reabrirConteudo(id, justificacaoReabertura.trim());
      setJustificacaoReabertura('');
      setMensagem('Conteúdo reaberto para nova verificação com registo corretivo na cadeia.');
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    } finally {
      setReabrindo(false);
    }
  };

  return (
    <Layout>
      <Link to="/" className="back-link">
        <ArrowLeft size={15} aria-hidden="true" />
        Voltar aos conteúdos
      </Link>

      <div className="page-header">
        <div>
          <h1 className="page-title">Impacto e bloqueio</h1>
          <p className="page-subtitle">
            Lista todos os derivados e peças que usam este conteúdo, incluindo ligações em cadeia e
            ciclos.
          </p>
        </div>
        {conteudo && conteudo.estado !== 'Bloqueado' && (
          <button
            type="button"
            className="btn btn-danger"
            onClick={() => setModalAberto(true)}
          >
            <ShieldAlert size={16} aria-hidden="true" />
            Invalidar e bloquear
          </button>
        )}
      </div>

      {erro && (
        <div className="alert alert-danger" role="alert">
          {erro}
        </div>
      )}
      {mensagem && (
        <div className="alert alert-success" role="status">
          {mensagem}
        </div>
      )}

      {carregando ? (
        <div className="skeleton" style={{ height: 220 }} />
      ) : (
        conteudo &&
        impacto && (
          <>
            <section className="card">
              <div className="row-between">
                <div>
                  <h2 className="card-title" style={{ marginBottom: '0.25rem' }}>
                    {conteudo.titulo}
                  </h2>
                  <span className="hash-chip">{conteudo.id}</span>
                </div>
                <div className="row-wrap">
                  <BadgeEstado estado={conteudo.estado} />
                  <BadgeSuspeito suspeito={conteudo.suspeito} />
                  <span className="badge badge-info">
                    <Clock size={13} aria-hidden="true" />
                    Pesquisa concluída em {impacto.duracao_ms} ms
                  </span>
                </div>
              </div>

              {conteudo.estado === 'Bloqueado' && (
                <div className="alert alert-danger" style={{ marginTop: '0.9rem', marginBottom: 0 }}>
                  <strong>Bloqueado em {formatarData(conteudo.bloqueado_em)}:</strong>{' '}
                  {conteudo.motivo_bloqueio}
                </div>
              )}
            </section>

            {conteudo.estado === 'Bloqueado' &&
              (utilizador?.perfil === 'verificador' ||
                utilizador?.perfil === 'editor_responsavel') && (
                <form className="card" onSubmit={handleReabrir}>
                  <h2 className="card-title">
                    <RotateCcw size={18} color="#4f46e5" aria-hidden="true" />
                    Reabrir conteúdo após correção
                  </h2>
                  <p className="muted" style={{ marginTop: 0 }}>
                    Regista uma correção na cadeia imutável e move o conteúdo de{' '}
                    <strong>Bloqueado</strong> para <strong>Em verificação</strong>.
                  </p>
                  <div className="form-group">
                    <label htmlFor="reabrir-justificacao" className="form-label">
                      Justificação do registo corretivo (obrigatória)
                    </label>
                    <textarea
                      id="reabrir-justificacao"
                      className="textarea"
                      value={justificacaoReabertura}
                      onChange={(e) => setJustificacaoReabertura(e.target.value)}
                      placeholder="Descreva a correção confirmada que justifica a reabertura..."
                      required
                    />
                  </div>
                  <button type="submit" className="btn btn-primary" disabled={reabrindo}>
                    <RotateCcw size={15} aria-hidden="true" />
                    {reabrindo ? 'A reabrir...' : 'Reabrir para verificação'}
                  </button>
                </form>
              )}

            <div className="stats-grid" style={{ gridTemplateColumns: 'repeat(3, minmax(0, 1fr))' }}>
              <div className="stat-card" style={{ cursor: 'default' }}>
                <span className="stat-label">Derivados</span>
                <span className="stat-value">{impacto.total_derivados}</span>
              </div>
              <div className="stat-card" style={{ cursor: 'default' }}>
                <span className="stat-label">Peças afetadas</span>
                <span className="stat-value">{impacto.total_pecas_afetadas}</span>
              </div>
              <div className="stat-card" style={{ cursor: 'default' }}>
                <span className="stat-label">Peças publicadas</span>
                <span className="stat-value" style={{ color: '#be123c' }}>
                  {impacto.total_pecas_publicadas_afetadas}
                </span>
              </div>
            </div>

            <div className="grid-2">
              <section className="card">
                <h2 className="card-title">
                  <GitBranch size={18} color="#4f46e5" aria-hidden="true" />
                  Conteúdos derivados ({impacto.total_derivados})
                </h2>
                {impacto.derivados.length === 0 ? (
                  <p className="muted" style={{ margin: 0 }}>
                    Nenhum derivado registado.
                  </p>
                ) : (
                  <div className="table-wrap">
                    <table className="table">
                      <thead>
                        <tr>
                          <th>Nível</th>
                          <th>Conteúdo</th>
                          <th>Estado</th>
                        </tr>
                      </thead>
                      <tbody>
                        {impacto.derivados.map((d) => (
                          <tr key={d.conteudo_id}>
                            <td>
                              <strong>Nível {d.nivel}</strong>
                            </td>
                            <td>{d.titulo}</td>
                            <td>
                              <div className="row-wrap">
                                <BadgeEstado estado={d.estado} />
                                <BadgeSuspeito suspeito={d.suspeito} />
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              <section className="card">
                <h2 className="card-title">Peças afetadas ({impacto.total_pecas_afetadas})</h2>
                {impacto.pecas_afetadas.length === 0 ? (
                  <p className="muted" style={{ margin: 0 }}>
                    Nenhuma peça utiliza este conteúdo ou derivados dele.
                  </p>
                ) : (
                  <div className="table-wrap">
                    <table className="table">
                      <thead>
                        <tr>
                          <th>Peça</th>
                          <th>Estado</th>
                          <th>Responsável</th>
                        </tr>
                      </thead>
                      <tbody>
                        {impacto.pecas_afetadas.map((p) => (
                          <tr key={p.peca_id}>
                            <td>
                              <strong>{p.titulo}</strong>
                              <div className="muted">
                                {p.conteudos_afetados_ids.length} conteúdo(s) ligados
                              </div>
                            </td>
                            <td>
                              <span
                                className={`badge ${
                                  p.estado === 'publicada' ? 'badge-danger' : 'badge-warn'
                                }`}
                              >
                                {p.estado === 'publicada' ? 'Publicada (ação urgente)' : p.estado}
                              </span>
                            </td>
                            <td>
                              <strong>{p.responsavel_nome.split('(')[0].trim()}</strong>
                              <div className="muted">{p.responsavel_email}</div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            </div>

            <ModalInvalidacao
              aberto={modalAberto}
              tituloConteudo={conteudo.titulo}
              carregando={invalidando}
              onCancelar={() => setModalAberto(false)}
              onConfirmar={(m) => void handleInvalidar(m)}
            />
          </>
        )
      )}
    </Layout>
  );
};
