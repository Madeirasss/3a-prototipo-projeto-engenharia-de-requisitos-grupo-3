import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Archive,
  Bell,
  CheckCircle2,
  CopyPlus,
  Edit3,
  Eye,
  Film,
  FolderOpen,
  Globe,
  Image as ImageIcon,
  PlusCircle,
  RefreshCw,
  Search,
  ShieldAlert,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import {
  BadgeClassificacaoIA,
  BadgeEstado,
  BadgeSuspeito,
  formatarData,
  formatarNivelRisco,
  formatarOrigem,
} from '../components/Badges';
import { Layout } from '../components/Layout';
import type { ConteudoResumo, NotificacaoItem } from '../types/api';

type FiltroRapido = 'todos' | 'pendentes' | 'aprovados' | 'alertas';

export const ConteudosPage: React.FC = () => {
  const { utilizador } = useAuth();
  const [conteudos, setConteudos] = useState<ConteudoResumo[]>([]);
  const [notificacoes, setNotificacoes] = useState<NotificacaoItem[]>([]);

  const [filtroEstado, setFiltroEstado] = useState('');
  const [filtroRapido, setFiltroRapido] = useState<FiltroRapido>('todos');
  const [pesquisa, setPesquisa] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [reenvioId, setReenvioId] = useState<string | null>(null);
  const [reenvioTexto, setReenvioTexto] = useState('');

  const carregar = useCallback(async () => {
    setCarregando(true);
    setErro(null);
    try {
      const [lista, notifs] = await Promise.all([
        api.listarConteudos(),
        api.listarNotificacoes().catch(() => [] as NotificacaoItem[]),
      ]);
      setConteudos(lista);
      setNotificacoes(notifs.filter((n) => !n.lida));
    } catch (err) {
      if (err instanceof ApiError) {
        setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
      } else {
        setErro('Não foi possível carregar os conteúdos.');
      }
    } finally {
      setCarregando(false);
    }
  }, []);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const metricas = useMemo(() => {
    const pendentes = conteudos.filter(
      (c) =>
        c.estado === 'Pendente de verificação' ||
        c.estado === 'Em verificação' ||
        c.estado === 'Análise pendente'
    ).length;
    const aprovados = conteudos.filter(
      (c) => c.estado === 'Aprovado' || c.estado === 'Publicado'
    ).length;
    const alertas = conteudos.filter((c) => c.suspeito || c.estado === 'Bloqueado').length;
    return { total: conteudos.length, pendentes, aprovados, alertas };
  }, [conteudos]);

  const listaVisivel = useMemo(() => {
    const termo = pesquisa.trim().toLowerCase();
    return conteudos.filter((c) => {
      if (filtroEstado && c.estado !== filtroEstado) return false;
      if (filtroRapido === 'pendentes') {
        if (
          c.estado !== 'Pendente de verificação' &&
          c.estado !== 'Em verificação' &&
          c.estado !== 'Análise pendente'
        ) {
          return false;
        }
      } else if (filtroRapido === 'aprovados') {
        if (c.estado !== 'Aprovado' && c.estado !== 'Publicado') return false;
      } else if (filtroRapido === 'alertas') {
        if (!c.suspeito && c.estado !== 'Bloqueado') return false;
      }
      if (termo && !c.titulo.toLowerCase().includes(termo)) return false;
      return true;
    });
  }, [conteudos, filtroEstado, filtroRapido, pesquisa]);

  const handleReanalisar = async (id: string) => {
    try {
      await api.reanalisarIA(id);
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro(err.motivo);
    }
  };

  const handleReenviar = async (id: string) => {
    if (reenvioTexto.trim().length < 5) {
      setErro('Escreva uma resposta com pelo menos 5 caracteres para reenviar.');
      return;
    }
    setErro(null);
    try {
      await api.reenviarFornecedor(id, reenvioTexto.trim());
      setReenvioId(null);
      setReenvioTexto('');
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro(err.motivo);
    }
  };

  const handleMarcarLida = async (id: string) => {
    await api.marcarNotificacaoLida(id);
    setNotificacoes((prev) => prev.filter((n) => n.id !== id));
  };

  const handleArquivar = async (id: string) => {
    setErro(null);
    setSucesso(null);
    try {
      await api.arquivarConteudo(id);
      setSucesso('Conteúdo arquivado preservando o histórico imutável.');
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    }
  };

  const handleReutilizar = async (id: string, titulo: string) => {
    setErro(null);
    setSucesso(null);
    try {
      const novaPeca = await api.reutilizarConteudo(id, {
        titulo_derivado: `Reutilização: ${titulo}`,
        motivo_reutilizacao: 'Reutilização a partir do arquivo com preservação de proveniência.',
      });
      setSucesso(`Peça "${novaPeca.titulo}" criada em rascunho com a proveniência preservada.`);
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    }
  };

  return (
    <Layout>
      <div className="page-header">
        <div>
          <h1 className="page-title">Conteúdos digitais</h1>
          <p className="page-subtitle">
            {utilizador?.perfil === 'fornecedor' &&
              'Consulte os conteúdos que submeteu e os das peças em que participa.'}
            {utilizador?.perfil === 'verificador' &&
              'Reveja a origem, a análise de IA e o percurso de cada ficheiro antes da aprovação.'}
            {utilizador?.perfil === 'editor_imagem' &&
              'Registe recortes, ajustes ou conversões sobre conteúdos aprovados.'}
            {utilizador?.perfil === 'editor_responsavel' &&
              'Acompanhe conteúdos prontos para publicação e bloqueios ativos.'}
            {utilizador?.perfil === 'arquivo' && 'Consulte conteúdos já publicados ou arquivados.'}
          </p>
        </div>

        <div className="row-wrap">
          {utilizador?.perfil === 'fornecedor' && (
            <Link to="/submeter" className="btn btn-primary">
              <PlusCircle size={16} aria-hidden="true" />
              Nova submissão
            </Link>
          )}
          {utilizador?.perfil === 'editor_responsavel' && (
            <Link to="/pecas" className="btn btn-primary">
              Gerir peças
            </Link>
          )}
          <button type="button" className="btn btn-secondary" onClick={() => void carregar()}>
            <RefreshCw size={15} aria-hidden="true" />
            Atualizar
          </button>
        </div>
      </div>

      {/* Cartões de resumo clicáveis */}
      <div className="stats-grid">
        <button
          type="button"
          className={`stat-card ${filtroRapido === 'todos' && !filtroEstado ? 'selected' : ''}`}
          onClick={() => {
            setFiltroEstado('');
            setFiltroRapido('todos');
          }}
        >
          <span className="stat-label">Total visível</span>
          <span className="stat-value">{metricas.total}</span>
        </button>

        <button
          type="button"
          className={`stat-card ${filtroRapido === 'pendentes' ? 'selected' : ''}`}
          onClick={() => {
            setFiltroEstado('');
            setFiltroRapido('pendentes');
          }}
        >
          <span className="stat-label">Por verificar</span>
          <span className="stat-value" style={{ color: '#b45309' }}>
            {metricas.pendentes}
          </span>
        </button>

        <button
          type="button"
          className={`stat-card ${filtroRapido === 'aprovados' ? 'selected' : ''}`}
          onClick={() => {
            setFiltroEstado('');
            setFiltroRapido('aprovados');
          }}
        >
          <span className="stat-label">Aprovados e publicados</span>
          <span className="stat-value" style={{ color: '#059669' }}>
            {metricas.aprovados}
          </span>
        </button>

        <button
          type="button"
          className={`stat-card ${filtroRapido === 'alertas' ? 'selected' : ''}`}
          onClick={() => {
            setFiltroEstado('');
            setFiltroRapido('alertas');
          }}
        >
          <span className="stat-label">Suspeitos e bloqueados</span>
          <span className="stat-value" style={{ color: '#be123c' }}>
            {metricas.alertas}
          </span>
        </button>
      </div>

      {notificacoes.length > 0 && (
        <section className="card" aria-label="Alertas internos">
          <h2 className="card-title" style={{ color: '#92400e' }}>
            <Bell size={18} aria-hidden="true" />
            Notificações pendentes ({notificacoes.length})
          </h2>
          {notificacoes.map((n) => (
            <div key={n.id} className="alert alert-warn row-between" style={{ marginBottom: '0.6rem' }}>
              <div>
                <strong>{n.titulo}</strong>
                <div style={{ marginTop: '0.15rem' }}>{n.mensagem}</div>
              </div>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => void handleMarcarLida(n.id)}
              >
                <CheckCircle2 size={14} aria-hidden="true" />
                Marcar como lida
              </button>
            </div>
          ))}
        </section>
      )}

      {erro && (
        <div className="alert alert-danger" role="alert">
          {erro}
        </div>
      )}
      {sucesso && (
        <div className="alert alert-success row-between" role="status">
          <span>{sucesso}</span>
          <Link to="/pecas" className="btn btn-secondary btn-sm">
            Abrir peças
          </Link>
        </div>
      )}

      <div className="toolbar">
        <div className="search-box">
          <Search size={16} aria-hidden="true" />
          <input
            aria-label="Pesquisar conteúdos por título"
            type="text"
            className="input"
            placeholder="Pesquisar por título..."
            value={pesquisa}
            onChange={(e) => setPesquisa(e.target.value)}
          />
        </div>

        <select
          aria-label="Filtrar por estado"
          className="select"
          style={{ flex: '0 1 230px' }}
          value={filtroEstado}
          onChange={(e) => {
            setFiltroRapido('todos');
            setFiltroEstado(e.target.value);
          }}
        >
          <option value="">Todos os estados</option>
          <option value="Pendente de verificação">Pendente de verificação</option>
          <option value="Em verificação">Em verificação</option>
          <option value="Aprovado">Aprovado</option>
          <option value="Em edição">Em edição</option>
          <option value="Publicado">Publicado</option>
          <option value="Arquivado">Arquivado</option>
          <option value="Devolvido ao fornecedor">Devolvido ao fornecedor</option>
          <option value="Rejeitado">Rejeitado</option>
          <option value="Análise pendente">Análise pendente</option>
          <option value="Bloqueado">Bloqueado</option>
        </select>

        <button type="button" className="btn btn-secondary" onClick={() => void carregar()}>
          Aplicar
        </button>
      </div>

      {carregando ? (
        <div className="content-grid">
          <div className="skeleton" />
          <div className="skeleton" />
          <div className="skeleton" />
          <div className="skeleton" />
        </div>
      ) : listaVisivel.length === 0 ? (
        <div className="card empty-state">
          <div className="empty-state-icon">
            <FolderOpen size={24} aria-hidden="true" />
          </div>
          <p style={{ margin: 0, fontWeight: 600, color: 'var(--text)' }}>
            Nenhum conteúdo encontrado.
          </p>
          <p className="muted" style={{ marginTop: '0.25rem' }}>
            Ajuste os filtros ou submeta um novo ficheiro para começar.
          </p>
        </div>
      ) : (
        <div className="content-grid">
          {listaVisivel.map((c) => (
            <article key={c.id} className="content-card">
              <div>
                <div className="content-card-head">
                  <div className="row-wrap" style={{ alignItems: 'flex-start', flexWrap: 'nowrap' }}>
                    <span className="media-icon-box" aria-hidden="true">
                      {c.tipo_media === 'video' ? <Film size={19} /> : <ImageIcon size={19} />}
                    </span>
                    <div>
                      <h2 className="content-card-title">{c.titulo}</h2>
                      <div className="muted" style={{ fontSize: '0.8rem' }}>
                        {c.nome_ficheiro_original}
                      </div>
                    </div>
                  </div>
                  <BadgeEstado estado={c.estado} />
                </div>

                <div className="row-wrap" style={{ marginTop: '0.75rem' }}>
                  <BadgeSuspeito suspeito={c.suspeito} />
                  {c.ultima_analise_ia && (
                    <BadgeClassificacaoIA
                      classificacao={c.ultima_analise_ia.classificacao}
                      texto={`${c.ultima_analise_ia.indicacao_textual} (${Math.round(
                        c.ultima_analise_ia.probabilidade_ia * 100
                      )}%)`}
                    />
                  )}
                  {c.bloqueado_por_propagacao && (
                    <span className="badge badge-danger">
                      <AlertTriangle size={12} aria-hidden="true" />
                      Origem bloqueada
                    </span>
                  )}
                </div>

                <div className="content-meta-grid" style={{ marginTop: '0.85rem' }}>
                  <div>
                    <span className="meta-label">Origem declarada</span>
                    <span className="meta-val">{formatarOrigem(c.origem_declarada)}</span>
                  </div>
                  <div>
                    <span className="meta-label">Fonte</span>
                    <span className="meta-val">
                      {c.fonte ? `${c.fonte.pseudonimo} (risco ${formatarNivelRisco(c.fonte.nivel_risco)})` : 'Interna'}
                    </span>
                  </div>
                  <div>
                    <span className="meta-label">Captação</span>
                    <span className="meta-val">{formatarData(c.data_captacao)}</span>
                  </div>
                  <div>
                    <span className="meta-label">Região</span>
                    <span className="meta-val">{c.local_geral ?? 'Não indicada'}</span>
                  </div>
                </div>
              </div>

              <div>
                <div className="row-wrap">
                  {utilizador?.perfil === 'verificador' && (
                    <Link
                      to={`/conteudos/${c.id}/verificar`}
                      className="btn btn-primary btn-sm"
                    >
                      <Eye size={14} aria-hidden="true" />
                      Verificar
                    </Link>
                  )}
                  {utilizador?.perfil === 'editor_imagem' && c.estado === 'Aprovado' && (
                    <Link to={`/conteudos/${c.id}/editar`} className="btn btn-primary btn-sm">
                      <Edit3 size={14} aria-hidden="true" />
                      {c.tipo_media === 'video' ? 'Editar vídeo' : 'Editar imagem'}
                    </Link>
                  )}
                  {(utilizador?.perfil === 'verificador' ||
                    utilizador?.perfil === 'editor_responsavel') && (
                    <Link
                      to={`/conteudos/${c.id}/afetadas`}
                      className="btn btn-secondary btn-sm"
                    >
                      <ShieldAlert size={14} aria-hidden="true" />
                      Impacto e bloqueio
                    </Link>
                  )}
                  {c.estado === 'Publicado' && (
                    <Link
                      to={`/publico/conteudos/${c.id}`}
                      className="btn btn-secondary btn-sm"
                    >
                      <Globe size={14} aria-hidden="true" />
                      Página pública
                    </Link>
                  )}
                  {(utilizador?.perfil === 'verificador' ||
                    utilizador?.perfil === 'editor_responsavel' ||
                    utilizador?.perfil === 'arquivo') &&
                    (c.estado === 'Publicado' || c.estado === 'Rejeitado') && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => void handleArquivar(c.id)}
                      >
                        <Archive size={14} aria-hidden="true" />
                        Arquivar
                      </button>
                    )}
                  {(utilizador?.perfil === 'arquivo' ||
                    utilizador?.perfil === 'editor_responsavel') &&
                    (c.estado === 'Publicado' || c.estado === 'Arquivado') && (
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => void handleReutilizar(c.id, c.titulo)}
                      >
                        <CopyPlus size={14} aria-hidden="true" />
                        Reutilizar em peça
                      </button>
                    )}
                  {c.estado === 'Análise pendente' && (
                    <button
                      type="button"
                      className="btn btn-warning btn-sm"
                      onClick={() => void handleReanalisar(c.id)}
                    >
                      Repetir análise IA
                    </button>
                  )}
                  {utilizador?.perfil === 'fornecedor' &&
                    c.estado === 'Devolvido ao fornecedor' && (
                      <button
                        type="button"
                        className="btn btn-warning btn-sm"
                        onClick={() => setReenvioId(c.id)}
                      >
                        Responder e reenviar
                      </button>
                    )}
                </div>

                {reenvioId === c.id && (
                  <div style={{ marginTop: '0.75rem' }}>
                    <textarea
                      className="textarea"
                      placeholder="Escreva a informação adicional pedida pela verificação..."
                      value={reenvioTexto}
                      onChange={(e) => setReenvioTexto(e.target.value)}
                    />
                    <div className="row-wrap" style={{ marginTop: '0.45rem' }}>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => void handleReenviar(c.id)}
                      >
                        Enviar esclarecimento
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => setReenvioId(null)}
                      >
                        Cancelar
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </Layout>
  );
};
