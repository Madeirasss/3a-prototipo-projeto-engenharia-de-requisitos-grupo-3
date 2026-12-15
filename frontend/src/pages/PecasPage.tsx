import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Globe, Newspaper, Plus, Send, Trash2, X } from 'lucide-react';
import { api, ApiError } from '../api/client';
import { useAuth } from '../auth/AuthContext';
import { BadgeEstado, BadgeSuspeito, formatarData } from '../components/Badges';
import { Layout } from '../components/Layout';
import type { ConteudoResumo, Peca, Utilizador } from '../types/api';

export const PecasPage: React.FC = () => {
  const { utilizador } = useAuth();
  const ehEditorResp = utilizador?.perfil === 'editor_responsavel';

  const [pecas, setPecas] = useState<Peca[]>([]);
  const [conteudos, setConteudos] = useState<ConteudoResumo[]>([]);
  const [fornecedores, setFornecedores] = useState<Utilizador[]>([]);
  const [mostrarFormNova, setMostrarFormNova] = useState(false);
  const [titulo, setTitulo] = useState('');
  const [descricao, setDescricao] = useState('');
  const [participantes, setParticipantes] = useState<string[]>([]);
  const [selecaoConteudo, setSelecaoConteudo] = useState<Record<string, string>>({});

  const [erro, setErro] = useState<{ motivo: string; acao: string } | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(true);

  const carregar = useCallback(async () => {
    setCarregando(true);
    setErro(null);
    try {
      const listaPecas = await api.listarPecas();
      setPecas(listaPecas);
      if (ehEditorResp) {
        const [listaC, listaF] = await Promise.all([
          api.listarConteudos(),
          api.listarFornecedores(),
        ]);
        setConteudos(listaC);
        setFornecedores(listaF);
      }
    } catch (err) {
      if (err instanceof ApiError) setErro({ motivo: err.motivo, acao: err.acaoSugerida });
    } finally {
      setCarregando(false);
    }
  }, [ehEditorResp]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const handleCriarPeca = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro(null);
    setSucesso(null);
    try {
      const criada = await api.criarPeca({
        titulo: titulo.trim(),
        descricao: descricao.trim() || undefined,
        participantes_ids: participantes,
      });
      setTitulo('');
      setDescricao('');
      setParticipantes([]);
      setMostrarFormNova(false);
      setSucesso(`Peça "${criada.titulo}" criada.`);
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro({ motivo: err.motivo, acao: err.acaoSugerida });
    }
  };

  const handleAssociar = async (pecaId: string) => {
    const cid = selecaoConteudo[pecaId];
    if (!cid) return;
    setErro(null);
    setSucesso(null);
    try {
      await api.associarConteudoPeca(pecaId, cid);
      setSucesso('Conteúdo associado à peça.');
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro({ motivo: err.motivo, acao: err.acaoSugerida });
    }
  };

  const handleRemover = async (pecaId: string, cid: string) => {
    setErro(null);
    try {
      await api.removerConteudoPeca(pecaId, cid);
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro({ motivo: err.motivo, acao: err.acaoSugerida });
    }
  };

  const handlePublicar = async (pecaId: string) => {
    setErro(null);
    setSucesso(null);
    try {
      const res = await api.publicarPeca(pecaId);
      setSucesso(res.mensagem);
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro({ motivo: err.motivo, acao: err.acaoSugerida });
    }
  };

  const toggleParticipante = (uid: string) => {
    setParticipantes((prev) =>
      prev.includes(uid) ? prev.filter((item) => item !== uid) : [...prev, uid]
    );
  };

  return (
    <Layout>
      <div className="page-header">
        <div>
          <h1 className="page-title">Peças e publicação</h1>
          <p className="page-subtitle">
            Uma peça só pode ser publicada quando todos os conteúdos associados estão aprovados e
            sem bloqueio.
          </p>
        </div>

        {ehEditorResp && (
          <button
            type="button"
            className={mostrarFormNova ? 'btn btn-secondary' : 'btn btn-primary'}
            onClick={() => setMostrarFormNova((prev) => !prev)}
          >
            {mostrarFormNova ? (
              <>
                <X size={16} aria-hidden="true" />
                Fechar formulário
              </>
            ) : (
              <>
                <Plus size={16} aria-hidden="true" />
                Nova peça
              </>
            )}
          </button>
        )}
      </div>

      {erro && (
        <div className="alert alert-danger" role="alert">
          <strong>{erro.motivo}</strong>
          {erro.acao && <div style={{ marginTop: '0.2rem' }}>{erro.acao}</div>}
        </div>
      )}

      {sucesso && (
        <div className="alert alert-success" role="status">
          <div className="row-wrap">
            <CheckCircle2 size={16} aria-hidden="true" />
            <span>{sucesso}</span>
          </div>
        </div>
      )}

      {ehEditorResp && mostrarFormNova && (
        <form className="card animate-in" onSubmit={handleCriarPeca}>
          <h2 className="card-title">Criar nova peça</h2>
          <div className="grid-2">
            <div className="form-group">
              <label htmlFor="peca-titulo" className="form-label">
                Título da peça
              </label>
              <input
                id="peca-titulo"
                className="input"
                value={titulo}
                onChange={(e) => setTitulo(e.target.value)}
                placeholder="Ex.: Reportagem sobre o porto do Funchal"
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="peca-desc" className="form-label">
                Nota curta (opcional)
              </label>
              <input
                id="peca-desc"
                className="input"
                value={descricao}
                onChange={(e) => setDescricao(e.target.value)}
                placeholder="Contexto breve da peça"
              />
            </div>
          </div>

          {fornecedores.length > 0 && (
            <div className="form-group">
              <span className="form-label">Jornalistas participantes</span>
              <div className="row-wrap">
                {fornecedores.map((f) => (
                  <label
                    key={f.id}
                    className={`choice-pill ${participantes.includes(f.id) ? 'active' : ''}`}
                    style={{ padding: '0.4rem 0.75rem' }}
                  >
                    <input
                      type="checkbox"
                      checked={participantes.includes(f.id)}
                      onChange={() => toggleParticipante(f.id)}
                    />
                    {f.nome.split('(')[0].trim()}
                  </label>
                ))}
              </div>
            </div>
          )}

          <button type="submit" className="btn btn-primary">
            Guardar peça
          </button>
        </form>
      )}

      {carregando ? (
        <div>
          <div className="skeleton" style={{ height: 170 }} />
          <div className="skeleton" style={{ height: 170 }} />
        </div>
      ) : pecas.length === 0 ? (
        <div className="card empty-state">
          <p style={{ margin: 0, fontWeight: 600 }}>Ainda não existem peças registadas.</p>
        </div>
      ) : (
        pecas.map((p) => (
          <section key={p.id} className="card" aria-label={`Peça ${p.titulo}`}>
            <div className="row-between" style={{ marginBottom: '0.8rem' }}>
              <div>
                <h2 className="card-title" style={{ marginBottom: '0.2rem' }}>
                  <Newspaper size={18} color="#4f46e5" aria-hidden="true" />
                  {p.titulo}
                </h2>
                <div className="muted">
                  Responsável: <strong>{p.responsavel_nome.split('(')[0].trim()}</strong>. Criada em{' '}
                  {formatarData(p.criado_em)}
                  {p.publicado_em ? `. Publicada em ${formatarData(p.publicado_em)}` : ''}
                </div>
              </div>
              <div className="row-wrap">
                <span
                  className={`badge ${p.estado === 'publicada' ? 'badge-success' : 'badge-warn'}`}
                >
                  {p.estado === 'publicada' ? 'Publicada' : 'Rascunho'}
                </span>
                {p.estado === 'publicada' && (
                  <Link to={`/publico/pecas/${p.id}`} className="btn btn-secondary btn-sm">
                    <Globe size={14} aria-hidden="true" />
                    Abrir página pública
                  </Link>
                )}
                {ehEditorResp && p.estado !== 'publicada' && (
                  <button
                    type="button"
                    className="btn btn-success btn-sm"
                    onClick={() => void handlePublicar(p.id)}
                  >
                    <Send size={14} aria-hidden="true" />
                    Autorizar publicação
                  </button>
                )}
              </div>
            </div>

            {p.participantes.length > 0 && (
              <div className="muted" style={{ marginBottom: '0.75rem' }}>
                Participantes: {p.participantes.map((pt) => pt.nome.split('(')[0].trim()).join(', ')}
              </div>
            )}

            <div className="table-wrap" style={{ marginBottom: '0.85rem' }}>
              <table className="table">
                <thead>
                  <tr>
                    <th>Conteúdo</th>
                    <th>Ligação</th>
                    <th>Estado</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {p.conteudos.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="muted">
                        Nenhum conteúdo associado.
                      </td>
                    </tr>
                  ) : (
                    p.conteudos.map((item) => (
                      <tr key={item.conteudo_id}>
                        <td>
                          <strong>{item.titulo}</strong>
                        </td>
                        <td>
                          <span className="badge badge-neutral">
                            {item.direto ? 'Conteúdo direto' : 'Origem de derivado'}
                          </span>
                        </td>
                        <td>
                          <div className="row-wrap">
                            <BadgeEstado estado={item.estado} />
                            <BadgeSuspeito suspeito={item.suspeito} />
                          </div>
                        </td>
                        <td>
                          <div className="row-wrap">
                            {item.estado === 'Publicado' && (
                              <Link
                                to={`/publico/conteudos/${item.conteudo_id}`}
                                className="btn btn-secondary btn-sm"
                              >
                                Resumo público
                              </Link>
                            )}
                            {ehEditorResp && p.estado !== 'publicada' && item.direto && (
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                onClick={() => void handleRemover(p.id, item.conteudo_id)}
                              >
                                <Trash2 size={13} aria-hidden="true" />
                                Remover
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {ehEditorResp && p.estado !== 'publicada' && (
              <div className="row-wrap">
                <select
                  aria-label={`Selecionar conteúdo para associar à peça ${p.titulo}`}
                  className="select"
                  style={{ flex: '1 1 260px' }}
                  value={selecaoConteudo[p.id] ?? ''}
                  onChange={(e) =>
                    setSelecaoConteudo((prev) => ({ ...prev, [p.id]: e.target.value }))
                  }
                >
                  <option value="">Escolher conteúdo para associar...</option>
                  {conteudos.map((c) => (
                    <option key={c.id} value={c.id}>
                      [{c.estado}] {c.titulo}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => void handleAssociar(p.id)}
                >
                  Associar
                </button>
              </div>
            )}
          </section>
        ))
      )}
    </Layout>
  );
};
