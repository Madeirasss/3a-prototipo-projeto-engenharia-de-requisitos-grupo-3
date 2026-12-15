import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Cpu,
  History,
  ShieldAlert,
  ShieldCheck,
  Undo2,
  XCircle,
} from 'lucide-react';
import { api, ApiError, getMediaUrl, getOriginalCofreUrl } from '../api/client';
import {
  BadgeClassificacaoIA,
  BadgeEstado,
  BadgeSuspeito,
  formatarData,
  formatarNivelRisco,
  formatarOrigem,
  formatarTipoOperacao,
} from '../components/Badges';
import { Layout } from '../components/Layout';
import { ModalInvalidacao } from '../components/ModalInvalidacao';
import type { VistaVerificacao } from '../types/api';

/**
 * Vista única do verificador (RF-18, RI-01, RI-02, RNF-02, RNF-13).
 */
export const VerificacaoPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [vista, setVista] = useState<VistaVerificacao | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [acaoAtiva, setAcaoAtiva] = useState<'aprovar' | 'devolver' | 'rejeitar'>('aprovar');
  const [justificacao, setJustificacao] = useState('');
  const [motivo, setMotivo] = useState('');
  const [explicacoes, setExplicacoes] = useState<Record<string, string>>({});
  const [submetendo, setSubmetendo] = useState(false);
  const [modalInvalidar, setModalInvalidar] = useState(false);

  const carregar = useCallback(
    async (abrir: boolean) => {
      if (!id) return;
      setCarregando(true);
      setErro(null);
      try {
        const dados = abrir ? await api.abrirVerificacao(id) : await api.obterVerificacao(id);
        setVista(dados);
      } catch (err) {
        if (err instanceof ApiError) {
          setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
        } else {
          setErro('Não foi possível abrir a verificação.');
        }
      } finally {
        setCarregando(false);
      }
    },
    [id]
  );

  useEffect(() => {
    void carregar(true);
  }, [carregar]);

  const handleExplicar = async (incId: string) => {
    if (!id) return;
    const texto = (explicacoes[incId] ?? '').trim();
    if (texto.length < 5) {
      setErro('Escreva uma explicação com pelo menos 5 caracteres.');
      return;
    }
    setErro(null);
    try {
      await api.explicarIncoerencia(id, incId, texto);
      await carregar(false);
      setSucesso('Explicação registada.');
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    }
  };

  const handleParecer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id) return;
    setErro(null);
    setSucesso(null);
    setSubmetendo(true);
    try {
      const atualizada = await api.registarParecer(id, {
        decisao: acaoAtiva,
        motivo: acaoAtiva !== 'aprovar' ? motivo.trim() : undefined,
        justificacao: acaoAtiva === 'aprovar' ? justificacao.trim() || undefined : undefined,
      });
      setVista(atualizada);
      setSucesso(`Parecer registado. Estado atualizado para ${atualizada.conteudo.estado}.`);
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    } finally {
      setSubmetendo(false);
    }
  };

  const handleInvalidar = async (motivoBloqueio: string) => {
    if (!id) return;
    setSubmetendo(true);
    setErro(null);
    try {
      await api.invalidarConteudo(id, motivoBloqueio, true);
      setModalInvalidar(false);
      navigate(`/conteudos/${id}/afetadas`);
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    } finally {
      setSubmetendo(false);
    }
  };

  if (carregando) {
    return (
      <Layout>
        <div className="grid-verif">
          <div className="skeleton" style={{ height: 360 }} />
          <div className="skeleton" style={{ height: 360 }} />
        </div>
      </Layout>
    );
  }

  if (!vista) {
    return (
      <Layout>
        <div className="alert alert-danger">{erro ?? 'Conteúdo indisponível.'}</div>
        <Link to="/" className="btn btn-secondary">
          Voltar à lista
        </Link>
      </Layout>
    );
  }

  const c = vista.conteudo;
  const ia = c.ultima_analise_ia;
  const probPct = ia ? Math.round(ia.probabilidade_ia * 100) : 0;
  const limiarPct = ia ? Math.round(ia.limiar_aplicado * 100) : 50;
  const emAnaliseHumana =
    c.estado === 'Em verificação' || c.estado === 'Pendente de verificação';

  return (
    <Layout>
      <Link to="/" className="back-link">
        <ArrowLeft size={15} aria-hidden="true" />
        Voltar aos conteúdos
      </Link>

      <div className="page-header">
        <div>
          <h1 className="page-title">{c.titulo}</h1>
          <div className="row-wrap" style={{ marginTop: '0.55rem' }}>
            <BadgeEstado estado={c.estado} />
            <BadgeSuspeito suspeito={c.suspeito} />
            <span
              className={`badge ${
                vista.integridade_cadeia.integra ? 'badge-success' : 'badge-danger'
              }`}
            >
              {vista.integridade_cadeia.integra ? (
                <>
                  <ShieldCheck size={13} aria-hidden="true" />
                  Cadeia íntegra ({vista.integridade_cadeia.total_registos} registos)
                </>
              ) : (
                <>
                  <ShieldAlert size={13} aria-hidden="true" />
                  Quebra na cadeia detetada
                </>
              )}
            </span>
            <span className="badge badge-neutral">Carregado em {vista.tempo_carregamento_ms} ms</span>
          </div>
        </div>

        {c.estado !== 'Bloqueado' && (
          <button
            type="button"
            className="btn btn-danger-outline btn-sm"
            onClick={() => setModalInvalidar(true)}
          >
            <ShieldAlert size={15} aria-hidden="true" />
            Invalidar e bloquear
          </button>
        )}
      </div>

      {c.suspeito && (
        <div className="alert alert-danger" role="alert">
          <strong>Conteúdo marcado como suspeito.</strong> Requer revisão humana e justificação
          obrigatória caso decida aprovar. O sistema nunca bloqueia automaticamente apenas com base
          na IA.
        </div>
      )}

      {erro && (
        <div className="alert alert-danger" role="alert">
          {erro}
        </div>
      )}
      {sucesso && (
        <div className="alert alert-success" role="status">
          {sucesso}
        </div>
      )}

      <div className="grid-verif">
        {/* Coluna esquerda: Ficheiro e Origem */}
        <div>
          <section className="card" aria-label="Pré-visualização do conteúdo">
            <h2 className="card-title">Ficheiro submetido</h2>
            {c.estado === 'Bloqueado' ? (
              <div className="alert alert-danger" style={{ marginBottom: 0 }}>
                <strong>Ficheiro bloqueado.</strong> A visualização e a descarga foram impedidas.
                <div style={{ marginTop: '0.25rem' }}>Motivo: {c.motivo_bloqueio}</div>
              </div>
            ) : (
              <>
                <div className="media-frame">
                  {c.tipo_media === 'video' ? (
                    <video className="media-preview" controls src={getMediaUrl(c.id)}>
                      O seu navegador não suporta vídeo MP4.
                    </video>
                  ) : (
                    <img className="media-preview" src={getMediaUrl(c.id)} alt={c.titulo} />
                  )}
                </div>
                {(ia?.conteudo_sensivel || c.tem_original_cofre) && (
                  <div className="alert alert-info" style={{ marginTop: '0.75rem', marginBottom: 0 }}>
                    <strong>Conteúdo sensível protegido:</strong>{' '}
                    {ia?.conteudo_sensivel
                      ? 'Foram detetados rostos ou elementos sensíveis; a cópia de trabalho apresenta desfoque de privacidade.'
                      : 'Ficheiro guardado em cofre cifrado.'}
                    {c.tem_original_cofre && (
                      <div style={{ marginTop: '0.45rem' }}>
                        <a
                          href={getOriginalCofreUrl(c.id)}
                          target="_blank"
                          rel="noreferrer"
                          className="btn btn-secondary btn-sm"
                        >
                          Consultar original sem desfoque no cofre (auditado)
                        </a>
                      </div>
                    )}
                  </div>
                )}
              </>
            )}
          </section>

          <section className="card" aria-label="Origem e fonte">
            <h2 className="card-title">Origem e fonte</h2>
            <dl className="spec-list">
              <div className="spec-row">
                <dt>Origem declarada</dt>
                <dd>{formatarOrigem(c.origem_declarada)}</dd>
              </div>
              <div className="spec-row">
                <dt>Fonte (pseudónimo anónimo)</dt>
                <dd>
                  {c.fonte
                    ? `${c.fonte.pseudonimo} (risco ${formatarNivelRisco(c.fonte.nivel_risco)})`
                    : 'Sem fonte confidencial associada'}
                </dd>
              </div>
              <div className="spec-row">
                <dt>Data da captação</dt>
                <dd>{formatarData(c.data_captacao)}</dd>
              </div>
              <div className="spec-row">
                <dt>Localização exata (uso interno)</dt>
                <dd>{c.local_captacao ?? 'Ocultada'}</dd>
              </div>
              <div className="spec-row">
                <dt>Região pública</dt>
                <dd>{c.local_geral ?? 'Não indicada'}</dd>
              </div>
              <div className="spec-row">
                <dt>Impressão digital (SHA-256)</dt>
                <dd>
                  <span className="hash-chip">{c.hash_sha256}</span>
                </dd>
              </div>
            </dl>
          </section>
        </div>

        {/* Coluna direita: IA, Incoerências, Decisão e Percurso */}
        <div>
          <section className="card" aria-label="Análise de IA">
            <h2 className="card-title">
              <Cpu size={18} color="#4f46e5" aria-hidden="true" />
              Análise automática de IA
            </h2>
            {ia ? (
              <div>
                <div className="row-between">
                  <BadgeClassificacaoIA
                    classificacao={ia.classificacao}
                    texto={ia.indicacao_textual}
                  />
                  <strong style={{ fontSize: '0.95rem' }}>
                    Probabilidade IA: {probPct}% (limiar {limiarPct}%)
                  </strong>
                </div>
                <div className="prob-bar-track" aria-hidden="true">
                  <div
                    className="prob-bar-fill"
                    style={{
                      width: `${probPct}%`,
                      background:
                        probPct > limiarPct
                          ? 'linear-gradient(90deg, #f43f5e, #be123c)'
                          : 'linear-gradient(90deg, #10b981, #059669)',
                    }}
                  />
                </div>
                <div className="muted">
                  Modelo local: <code>{ia.modelo_nome}</code> ({ia.duracao_ms} ms)
                </div>
              </div>
            ) : (
              <p className="muted" style={{ margin: 0 }}>
                Sem análise automática registada.
              </p>
            )}
          </section>

          <section className="card" aria-label="Incoerências detetadas">
            <h2 className="card-title">
              <AlertTriangle size={18} color="#d97706" aria-hidden="true" />
              Incoerências ({c.incoerencias.length})
            </h2>
            {c.incoerencias.length === 0 ? (
              <div className="alert alert-success" style={{ marginBottom: 0 }}>
                Sem incoerências na cadeia de registos.
              </div>
            ) : (
              c.incoerencias.map((inc) => (
                <div
                  key={inc.id}
                  className={`alert ${
                    inc.resolvida
                      ? 'alert-info'
                      : inc.gravidade === 'critica'
                        ? 'alert-danger'
                        : 'alert-warn'
                  }`}
                >
                  <div className="row-between">
                    <strong>{inc.gravidade === 'critica' ? 'Alerta crítico' : 'Aviso'}</strong>
                    <span className="badge badge-neutral">
                      {inc.resolvida ? 'Explicado' : 'Por explicar'}
                    </span>
                  </div>
                  <p style={{ margin: '0.35rem 0' }}>{inc.descricao}</p>
                  {inc.resolvida ? (
                    <div className="muted">Explicação: {inc.explicacao_resolucao}</div>
                  ) : inc.gravidade !== 'critica' ? (
                    <div className="row-wrap" style={{ marginTop: '0.5rem' }}>
                      <input
                        type="text"
                        className="input"
                        style={{ flex: 1 }}
                        placeholder="Escreva a explicação para esta lacuna..."
                        value={explicacoes[inc.id] ?? ''}
                        onChange={(e) =>
                          setExplicacoes((prev) => ({ ...prev, [inc.id]: e.target.value }))
                        }
                      />
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => void handleExplicar(inc.id)}
                      >
                        Guardar explicação
                      </button>
                    </div>
                  ) : (
                    <div style={{ fontWeight: 600 }}>
                      Impede aprovação. Rejeite ou invalide o conteúdo.
                    </div>
                  )}
                </div>
              ))
            )}
          </section>

          {emAnaliseHumana && (
            <section className="card" aria-label="Parecer do verificador">
              <h2 className="card-title">Registar parecer</h2>

              {vista.motivos_bloqueio_aprovacao.length > 0 && (
                <div className="alert alert-warn">
                  <strong>Aprovação bloqueada:</strong>
                  <ul style={{ margin: '0.35rem 0 0 1.2rem', padding: 0 }}>
                    {vista.motivos_bloqueio_aprovacao.map((m) => (
                      <li key={m}>{m}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="tabs" role="tablist" aria-label="Escolher decisão">
                <button
                  type="button"
                  role="tab"
                  aria-selected={acaoAtiva === 'aprovar'}
                  className={`tab-btn ${acaoAtiva === 'aprovar' ? 'active' : ''}`}
                  onClick={() => setAcaoAtiva('aprovar')}
                >
                  <CheckCircle2 size={15} aria-hidden="true" />
                  Aprovar
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={acaoAtiva === 'devolver'}
                  className={`tab-btn ${acaoAtiva === 'devolver' ? 'active' : ''}`}
                  onClick={() => setAcaoAtiva('devolver')}
                >
                  <Undo2 size={15} aria-hidden="true" />
                  Devolver
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={acaoAtiva === 'rejeitar'}
                  className={`tab-btn ${acaoAtiva === 'rejeitar' ? 'active' : ''}`}
                  onClick={() => setAcaoAtiva('rejeitar')}
                >
                  <XCircle size={15} aria-hidden="true" />
                  Rejeitar
                </button>
              </div>

              <form onSubmit={handleParecer}>
                {acaoAtiva === 'aprovar' ? (
                  <div className="form-group">
                    <label htmlFor="verif-justificacao" className="form-label">
                      {vista.exige_justificacao
                        ? 'Justificação (obrigatória para conteúdo suspeito)'
                        : 'Nota de aprovação (opcional)'}
                    </label>
                    <textarea
                      id="verif-justificacao"
                      className="textarea"
                      value={justificacao}
                      onChange={(e) => setJustificacao(e.target.value)}
                      placeholder="Indique brevemente a base da sua decisão..."
                    />
                  </div>
                ) : (
                  <div className="form-group">
                    <label htmlFor="verif-motivo" className="form-label">
                      {acaoAtiva === 'devolver'
                        ? 'Informação a pedir ao jornalista (obrigatório)'
                        : 'Motivo da rejeição (obrigatório)'}
                    </label>
                    <textarea
                      id="verif-motivo"
                      className="textarea"
                      value={motivo}
                      onChange={(e) => setMotivo(e.target.value)}
                      placeholder={
                        acaoAtiva === 'devolver'
                          ? 'Descreva que esclarecimentos faltam...'
                          : 'Explique por que razão o conteúdo é rejeitado...'
                      }
                      required
                    />
                  </div>
                )}

                {acaoAtiva === 'aprovar' && (
                  <button
                    type="submit"
                    className="btn btn-success"
                    disabled={submetendo || !vista.pode_aprovar}
                  >
                    <CheckCircle2 size={16} aria-hidden="true" />
                    Aprovar conteúdo
                  </button>
                )}
                {acaoAtiva === 'devolver' && (
                  <button type="submit" className="btn btn-warning" disabled={submetendo}>
                    <Undo2 size={16} aria-hidden="true" />
                    Devolver ao fornecedor
                  </button>
                )}
                {acaoAtiva === 'rejeitar' && (
                  <button type="submit" className="btn btn-danger" disabled={submetendo}>
                    <XCircle size={16} aria-hidden="true" />
                    Rejeitar conteúdo
                  </button>
                )}
              </form>
            </section>
          )}

          <section className="card" aria-label="Percurso completo">
            <h2 className="card-title">
              <History size={18} color="#4f46e5" aria-hidden="true" />
              Percurso registado ({c.operacoes.length})
            </h2>
            <ol className="timeline">
              {c.operacoes.map((op) => (
                <li key={op.id} className="timeline-item">
                  <div className="row-between">
                    <strong>
                      {op.ordem}. {formatarTipoOperacao(op.tipo)}
                    </strong>
                    <span className="muted">{formatarData(op.data_hora)}</span>
                  </div>
                  <div className="muted">
                    Responsável: {op.autor_nome ?? op.autor_sistema ?? 'Sistema GIC'}
                  </div>
                  {op.hash_antes && op.hash_depois && op.hash_antes !== op.hash_depois && (
                    <div className="mono muted" style={{ marginTop: '0.2rem' }}>
                      Hash alterado: {op.hash_antes.slice(0, 12)} para {op.hash_depois.slice(0, 12)}
                    </div>
                  )}
                </li>
              ))}
            </ol>
          </section>
        </div>
      </div>

      <ModalInvalidacao
        aberto={modalInvalidar}
        tituloConteudo={c.titulo}
        carregando={submetendo}
        onCancelar={() => setModalInvalidar(false)}
        onConfirmar={(m) => void handleInvalidar(m)}
      />
    </Layout>
  );
};
