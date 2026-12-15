import React, { useCallback, useEffect, useState } from 'react';
import { Settings, Shield, Users } from 'lucide-react';
import { api, ApiError } from '../api/client';
import { formatarData, formatarPerfil } from '../components/Badges';
import { Layout } from '../components/Layout';
import type { AuditoriaItem, ConfiguracaoSistema, PerfilNome, Utilizador } from '../types/api';

const NOMES_CONFIG: Record<string, string> = {
  limiar_probabilidade_ia: 'Limiar de probabilidade de IA (0.0 a 1.0)',
  intervalo_maximo_horas: 'Intervalo máximo sem explicação (horas)',
  formatos_aceites: 'Formatos de ficheiro aceites',
  organizacao_responsavel: 'Nome da organização no portal público',
};

export const AdminPage: React.FC = () => {
  const [aba, setAba] = useState<'utilizadores' | 'configuracoes' | 'auditoria'>('utilizadores');
  const [utilizadores, setUtilizadores] = useState<Utilizador[]>([]);
  const [configs, setConfigs] = useState<ConfiguracaoSistema[]>([]);
  const [valoresConfig, setValoresConfig] = useState<Record<string, string>>({});
  const [auditoria, setAuditoria] = useState<AuditoriaItem[]>([]);
  const [filtroAcao, setFiltroAcao] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [sucesso, setSucesso] = useState<string | null>(null);

  const [novoEmail, setNovoEmail] = useState('');
  const [novoNome, setNovoNome] = useState('');
  const [novaPassword, setNovaPassword] = useState('');
  const [novoPerfil, setNovoPerfil] = useState<PerfilNome>('fornecedor');

  const carregar = useCallback(async () => {
    setErro(null);
    try {
      const [u, cfg, aud] = await Promise.all([
        api.adminListarUtilizadores(),
        api.adminListarConfiguracoes(),
        api.adminListarAuditoria(filtroAcao || undefined),
      ]);
      setUtilizadores(u);
      setConfigs(cfg);
      const mapa: Record<string, string> = {};
      for (const item of cfg) mapa[item.chave] = item.valor;
      setValoresConfig(mapa);
      setAuditoria(aud);
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    }
  }, [filtroAcao]);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const handleGuardarConfig = async (chave: string) => {
    setErro(null);
    setSucesso(null);
    try {
      await api.adminAtualizarConfiguracao(chave, valoresConfig[chave] ?? '');
      setSucesso('Parâmetro guardado.');
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    }
  };

  const handleCriarUtilizador = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro(null);
    setSucesso(null);
    try {
      await api.adminCriarUtilizador({
        email: novoEmail,
        nome: novoNome,
        password: novaPassword,
        perfil: novoPerfil,
      });
      setNovoEmail('');
      setNovoNome('');
      setNovaPassword('');
      setSucesso('Utilizador criado.');
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    }
  };

  const handlePseudonimizar = async (uid: string) => {
    setErro(null);
    setSucesso(null);
    try {
      await api.adminAtualizarUtilizador(uid, { pseudonimizar: true });
      setSucesso('Conta desativada e pseudonimizada sem alterar o histórico da cadeia.');
      await carregar();
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    }
  };

  return (
    <Layout>
      <div className="page-header">
        <div>
          <h1 className="page-title">Administração</h1>
          <p className="page-subtitle">
            Gestão de contas, parâmetros do sistema e registo de auditoria. O administrador não tem
            acesso a ficheiros nem conteúdos de fontes.
          </p>
        </div>
      </div>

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

      <div className="tabs" role="tablist" aria-label="Secções de administração">
        <button
          type="button"
          role="tab"
          aria-selected={aba === 'utilizadores'}
          className={`tab-btn ${aba === 'utilizadores' ? 'active' : ''}`}
          onClick={() => setAba('utilizadores')}
        >
          <Users size={15} aria-hidden="true" />
          Utilizadores ({utilizadores.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={aba === 'configuracoes'}
          className={`tab-btn ${aba === 'configuracoes' ? 'active' : ''}`}
          onClick={() => setAba('configuracoes')}
        >
          <Settings size={15} aria-hidden="true" />
          Configurações
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={aba === 'auditoria'}
          className={`tab-btn ${aba === 'auditoria' ? 'active' : ''}`}
          onClick={() => setAba('auditoria')}
        >
          <Shield size={15} aria-hidden="true" />
          Auditoria ({auditoria.length})
        </button>
      </div>

      {aba === 'utilizadores' && (
        <section className="card animate-in">
          <h2 className="card-title">Criar e gerir utilizadores</h2>
          <form onSubmit={handleCriarUtilizador} className="row-wrap" style={{ marginBottom: '1.15rem' }}>
            <input
              className="input"
              style={{ flex: '1 1 170px' }}
              placeholder="Nome completo"
              value={novoNome}
              onChange={(e) => setNovoNome(e.target.value)}
              required
            />
            <input
              className="input"
              type="email"
              style={{ flex: '1 1 180px' }}
              placeholder="E-mail"
              value={novoEmail}
              onChange={(e) => setNovoEmail(e.target.value)}
              required
            />
            <input
              className="input"
              type="password"
              style={{ flex: '1 1 140px' }}
              placeholder="Palavra-passe (8+)"
              value={novaPassword}
              onChange={(e) => setNovaPassword(e.target.value)}
              required
            />
            <select
              className="select"
              style={{ flex: '0 1 185px' }}
              value={novoPerfil}
              onChange={(e) => setNovoPerfil(e.target.value as PerfilNome)}
            >
              <option value="fornecedor">Jornalista</option>
              <option value="editor_imagem">Editor de imagem</option>
              <option value="verificador">Verificador</option>
              <option value="editor_responsavel">Editor responsável</option>
              <option value="arquivo">Arquivo</option>
              <option value="direcao">Direção</option>
              <option value="administrador">Administrador</option>
            </select>
            <button type="submit" className="btn btn-primary btn-sm">
              Adicionar
            </button>
          </form>

          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Nome</th>
                  <th>E-mail</th>
                  <th>Cargo</th>
                  <th>Estado</th>
                  <th>Privacidade</th>
                </tr>
              </thead>
              <tbody>
                {utilizadores.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <strong>{u.nome}</strong>
                    </td>
                    <td>{u.email}</td>
                    <td>{formatarPerfil(u.perfil)}</td>
                    <td>
                      <span className={`badge ${u.ativo ? 'badge-success' : 'badge-neutral'}`}>
                        {u.pseudonimizado ? 'Pseudonimizado' : u.ativo ? 'Ativo' : 'Desativado'}
                      </span>
                    </td>
                    <td>
                      {!u.pseudonimizado && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => void handlePseudonimizar(u.id)}
                        >
                          Pseudonimizar
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {aba === 'configuracoes' && (
        <section className="card animate-in">
          <h2 className="card-title">Parâmetros ajustáveis</h2>
          <div className="grid-2">
            {configs.map((c) => (
              <div key={c.chave} className="form-group">
                <label htmlFor={`cfg-${c.chave}`} className="form-label">
                  {NOMES_CONFIG[c.chave] ?? c.chave}
                </label>
                <div className="row-wrap">
                  <input
                    id={`cfg-${c.chave}`}
                    className="input"
                    style={{ flex: 1 }}
                    value={valoresConfig[c.chave] ?? ''}
                    onChange={(e) =>
                      setValoresConfig((prev) => ({ ...prev, [c.chave]: e.target.value }))
                    }
                  />
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => void handleGuardarConfig(c.chave)}
                  >
                    Guardar
                  </button>
                </div>
                <span className="form-hint">{c.descricao}</span>
              </div>
            ))}
          </div>
        </section>
      )}

      {aba === 'auditoria' && (
        <section className="card animate-in">
          <div className="row-between" style={{ marginBottom: '0.9rem' }}>
            <h2 className="card-title" style={{ margin: 0 }}>
              Registo de auditoria
            </h2>
            <select
              aria-label="Filtrar eventos de auditoria"
              className="select"
              style={{ width: 'auto' }}
              value={filtroAcao}
              onChange={(e) => setFiltroAcao(e.target.value)}
            >
              <option value="">Todos os eventos</option>
              <option value="autenticacao">Autenticações</option>
              <option value="acesso_recusado">Acessos recusados (403)</option>
              <option value="bloqueio_conteudo">Bloqueios de conteúdos</option>
              <option value="bloqueio_conta_autenticacao">Contas bloqueadas (5 falhas)</option>
              <option value="alterar_configuracao">Alterações de configuração</option>
            </select>
          </div>

          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Data e hora</th>
                  <th>Evento</th>
                  <th>Resultado</th>
                  <th>Cargo</th>
                  <th>Recurso</th>
                </tr>
              </thead>
              <tbody>
                {auditoria.map((a) => (
                  <tr key={a.id}>
                    <td>{formatarData(a.data_hora)}</td>
                    <td>
                      <strong>{a.acao}</strong>
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          a.resultado === 'sucesso' ? 'badge-success' : 'badge-danger'
                        }`}
                      >
                        {a.resultado}
                      </span>
                    </td>
                    <td>{a.perfil ?? 'Sem sessão'}</td>
                    <td className="mono">{a.recurso ?? 'Sistema'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </Layout>
  );
};
