import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Shield, UploadCloud } from 'lucide-react';
import { api, ApiError } from '../api/client';
import { BadgeClassificacaoIA, BadgeEstado, BadgeSuspeito, formatarNivelRisco } from '../components/Badges';
import { Layout } from '../components/Layout';
import type {
  Fonte,
  NivelRiscoFonte,
  OrigemDeclarada,
  SubmissaoResponse,
  TipoMedia,
} from '../types/api';

function dataHoraLocalAtual(): string {
  const agora = new Date();
  const local = new Date(agora.getTime() - agora.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 16);
}

export const SubmeterPage: React.FC = () => {
  const [fontes, setFontes] = useState<Fonte[]>([]);
  const [ficheiro, setFicheiro] = useState<File | null>(null);
  const [titulo, setTitulo] = useState('');
  const [tipoMedia, setTipoMedia] = useState<TipoMedia>('imagem');
  const [dataCaptacao, setDataCaptacao] = useState(() => dataHoraLocalAtual());
  const [localCaptacao, setLocalCaptacao] = useState('');
  const [localGeral, setLocalGeral] = useState('');
  const [origemDeclarada, setOrigemDeclarada] = useState<OrigemDeclarada>('captado');
  const [ferramentaDeclarada, setFerramentaDeclarada] = useState('');
  const [modoFonte, setModoFonte] = useState<'nenhuma' | 'existente' | 'nova'>('existente');
  const [fonteId, setFonteId] = useState('');
  const [nivelRisco, setNivelRisco] = useState<NivelRiscoFonte>('alto');
  const [conteudoSensivelCofre, setConteudoSensivelCofre] = useState(false);

  const [submetendo, setSubmetendo] = useState(false);
  const [erro, setErro] = useState<{ motivo: string; acao: string } | null>(null);
  const [resultado, setResultado] = useState<SubmissaoResponse | null>(null);

  useEffect(() => {
    api
      .listarFontes()
      .then((lista) => {
        setFontes(lista);
        if (lista.length > 0) setFonteId(lista[0].id);
      })
      .catch(() => setFontes([]));
  }, []);

  const handleFicheiroChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null;
    setFicheiro(f);
    if (f) {
      if (f.name.toLowerCase().endsWith('.mp4')) {
        setTipoMedia('video');
      } else {
        setTipoMedia('imagem');
      }
      if (!titulo.trim()) {
        setTitulo(f.name.replace(/\.[^.]+$/, ''));
      }
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ficheiro) {
      setErro({
        motivo: 'Selecione uma imagem (JPEG ou PNG) ou um vídeo (MP4).',
        acao: 'Escolha um ficheiro do dispositivo ou use a câmara.',
      });
      return;
    }

    setErro(null);
    setResultado(null);
    setSubmetendo(true);

    try {
      const fd = new FormData();
      fd.append('ficheiro', ficheiro);
      fd.append('titulo', titulo.trim());
      fd.append('tipo_media', tipoMedia);
      fd.append('data_captacao', new Date(dataCaptacao).toISOString());
      fd.append('local_captacao', localCaptacao.trim());
      if (localGeral.trim()) fd.append('local_geral', localGeral.trim());
      fd.append('origem_declarada', origemDeclarada);
      fd.append('conteudo_sensivel_cofre', String(conteudoSensivelCofre));
      if (ferramentaDeclarada.trim()) fd.append('ferramenta_declarada', ferramentaDeclarada.trim());

      if (modoFonte === 'existente' && fonteId) {
        fd.append('fonte_id', fonteId);
      } else if (modoFonte === 'nova') {
        fd.append('criar_nova_fonte', 'true');
        fd.append('nivel_risco_fonte', nivelRisco);
      }

      const resp = await api.submeterConteudo(fd);
      setResultado(resp);
      if (modoFonte === 'nova') {
        const atualizadas = await api.listarFontes();
        setFontes(atualizadas);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setErro({ motivo: err.motivo, acao: err.acaoSugerida });
      } else {
        setErro({
          motivo: 'Não foi possível enviar o ficheiro.',
          acao: 'Verifique a ligação e tente novamente.',
        });
      }
    } finally {
      setSubmetendo(false);
    }
  };

  return (
    <Layout>
      <div className="container-narrow" style={{ padding: 0 }}>
        <Link to="/" className="back-link">
          <ArrowLeft size={15} aria-hidden="true" />
          Voltar aos conteúdos
        </Link>

        <div className="page-header">
          <div>
            <h1 className="page-title">Nova submissão</h1>
            <p className="page-subtitle">
              O ficheiro é guardado com impressão digital SHA-256 e enviado para análise local de
              inteligência artificial.
            </p>
          </div>
        </div>

        {erro && (
          <div className="alert alert-danger" role="alert">
            <strong>{erro.motivo}</strong>
            {erro.acao && <div style={{ marginTop: '0.2rem' }}>{erro.acao}</div>}
          </div>
        )}

        {resultado && (
          <div
            className={`alert ${resultado.duplicado ? 'alert-warn' : 'alert-success'}`}
            role="status"
          >
            <div className="row-wrap" style={{ marginBottom: '0.5rem' }}>
              <CheckCircle2 size={18} aria-hidden="true" />
              <strong>{resultado.mensagem}</strong>
            </div>
            <div className="row-wrap" style={{ marginBottom: '0.55rem' }}>
              <BadgeEstado estado={resultado.conteudo.estado} />
              <BadgeSuspeito suspeito={resultado.conteudo.suspeito} />
              {resultado.conteudo.ultima_analise_ia && (
                <BadgeClassificacaoIA
                  classificacao={resultado.conteudo.ultima_analise_ia.classificacao}
                  texto={`${resultado.conteudo.ultima_analise_ia.indicacao_textual} (${Math.round(
                    resultado.conteudo.ultima_analise_ia.probabilidade_ia * 100
                  )}%)`}
                />
              )}
            </div>
            <div className="hash-chip">SHA-256: {resultado.conteudo.hash_sha256}</div>
            {resultado.conteudo.fonte && (
              <div style={{ marginTop: '0.45rem', fontSize: '0.88rem' }}>
                Fonte associada: <strong>{resultado.conteudo.fonte.pseudonimo}</strong> (risco{' '}
                {formatarNivelRisco(resultado.conteudo.fonte.nivel_risco)})
              </div>
            )}
            <div style={{ marginTop: '0.75rem' }}>
              <Link to="/" className="btn btn-secondary btn-sm">
                Ver nos meus conteúdos
              </Link>
            </div>
          </div>
        )}

        <form className="card" onSubmit={handleSubmit}>
          <div className="form-group">
            <label htmlFor="sub-ficheiro" className="upload-zone">
              <UploadCloud
                size={28}
                color="#4f46e5"
                style={{ marginBottom: '0.35rem' }}
                aria-hidden="true"
              />
              <div style={{ fontWeight: 700, color: 'var(--text)' }}>
                {ficheiro ? ficheiro.name : 'Escolher imagem ou vídeo'}
              </div>
              <div className="muted" style={{ marginTop: '0.2rem' }}>
                {ficheiro
                  ? `${(ficheiro.size / 1024).toFixed(1)} KB prontos para envio`
                  : 'Formatos aceites: JPEG, PNG ou MP4 (galeria ou câmara)'}
              </div>
              <input
                id="sub-ficheiro"
                type="file"
                accept="image/jpeg,image/png,video/mp4"
                capture="environment"
                onChange={handleFicheiroChange}
                style={{ display: 'none' }}
              />
            </label>
          </div>

          <div className="form-group">
            <label className="choice-pill">
              <input
                type="checkbox"
                checked={conteudoSensivelCofre}
                onChange={(event) => setConteudoSensivelCofre(event.target.checked)}
              />
              Guardar conteúdo sensível no cofre cifrado
            </label>
            <span className="form-hint">
              O original fica cifrado e não é analisado automaticamente por IA.
            </span>
          </div>

          <div className="grid-2">
            <div className="form-group">
              <label htmlFor="sub-titulo" className="form-label">
                Título descritivo
              </label>
              <input
                id="sub-titulo"
                type="text"
                className="input"
                value={titulo}
                onChange={(e) => setTitulo(e.target.value)}
                placeholder="Ex.: Cobertura no cais do Funchal"
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="sub-tipo" className="form-label">
                Tipo de ficheiro
              </label>
              <select
                id="sub-tipo"
                className="select"
                value={tipoMedia}
                onChange={(e) => setTipoMedia(e.target.value as TipoMedia)}
              >
                <option value="imagem">Imagem (JPEG ou PNG)</option>
                <option value="video">Vídeo (MP4)</option>
              </select>
            </div>
          </div>

          <div className="grid-2">
            <div className="form-group">
              <label htmlFor="sub-data" className="form-label">
                Data e hora da captação
              </label>
              <input
                id="sub-data"
                type="datetime-local"
                className="input"
                value={dataCaptacao}
                onChange={(e) => setDataCaptacao(e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label htmlFor="sub-origem" className="form-label">
                Origem declarada
              </label>
              <select
                id="sub-origem"
                className="select"
                value={origemDeclarada}
                onChange={(e) => setOrigemDeclarada(e.target.value as OrigemDeclarada)}
              >
                <option value="captado">Captado no terreno (sem IA)</option>
                <option value="alterado_ia">Alterado com apoio de IA</option>
                <option value="gerado_ia">Gerado integralmente por IA</option>
                <option value="nao_declarada">Origem não declarada</option>
              </select>
            </div>
          </div>

          <div className="grid-2">
            <div className="form-group">
              <label htmlFor="sub-local-exato" className="form-label">
                Local exato da captação (apenas interno)
              </label>
              <input
                id="sub-local-exato"
                type="text"
                className="input"
                value={localCaptacao}
                onChange={(e) => setLocalCaptacao(e.target.value)}
                placeholder="Ex.: Cais 8, Funchal"
                required
              />
              <span className="form-hint">Nunca é mostrado na página pública.</span>
            </div>

            <div className="form-group">
              <label htmlFor="sub-local-geral" className="form-label">
                Região geral (visível ao público)
              </label>
              <input
                id="sub-local-geral"
                type="text"
                className="input"
                value={localGeral}
                onChange={(e) => setLocalGeral(e.target.value)}
                placeholder="Ex.: Região Autónoma da Madeira"
              />
            </div>
          </div>

          {(origemDeclarada === 'alterado_ia' || origemDeclarada === 'gerado_ia') && (
            <div className="form-group">
              <label htmlFor="sub-ferramenta" className="form-label">
                Ferramenta utilizada (opcional)
              </label>
              <input
                id="sub-ferramenta"
                type="text"
                className="input"
                value={ferramentaDeclarada}
                onChange={(e) => setFerramentaDeclarada(e.target.value)}
                placeholder="Indique o nome da ferramenta de edição ou geração"
              />
            </div>
          )}

          <div
            style={{
              padding: '1rem',
              borderRadius: '12px',
              background: 'var(--surface-subtle)',
              border: '1px solid var(--border)',
              marginBottom: '1.15rem',
            }}
          >
            <div className="row-wrap" style={{ marginBottom: '0.35rem' }}>
              <Shield size={16} color="#4f46e5" aria-hidden="true" />
              <strong style={{ fontSize: '0.92rem' }}>Fonte confidencial</strong>
            </div>
            <p className="muted" style={{ marginTop: 0, marginBottom: '0.75rem' }}>
              A identidade real da fonte nunca é pedida nem guardada. Escolha um pseudónimo ou crie
              um novo.
            </p>

            <div className="choice-grid" style={{ marginBottom: '0.85rem' }}>
              <label className={`choice-pill ${modoFonte === 'existente' ? 'active' : ''}`}>
                <input
                  type="radio"
                  name="modoFonte"
                  checked={modoFonte === 'existente'}
                  onChange={() => setModoFonte('existente')}
                />
                Fonte existente
              </label>
              <label className={`choice-pill ${modoFonte === 'nova' ? 'active' : ''}`}>
                <input
                  type="radio"
                  name="modoFonte"
                  checked={modoFonte === 'nova'}
                  onChange={() => setModoFonte('nova')}
                />
                Criar nova fonte
              </label>
              <label className={`choice-pill ${modoFonte === 'nenhuma' ? 'active' : ''}`}>
                <input
                  type="radio"
                  name="modoFonte"
                  checked={modoFonte === 'nenhuma'}
                  onChange={() => setModoFonte('nenhuma')}
                />
                Captação interna
              </label>
            </div>

            {modoFonte === 'existente' && (
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label htmlFor="sub-fonte-existente" className="form-label">
                  Pseudónimo
                </label>
                <select
                  id="sub-fonte-existente"
                  className="select"
                  value={fonteId}
                  onChange={(e) => setFonteId(e.target.value)}
                >
                  {fontes.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.pseudonimo} (risco {formatarNivelRisco(f.nivel_risco)})
                    </option>
                  ))}
                </select>
              </div>
            )}

            {modoFonte === 'nova' && (
              <div className="form-group" style={{ marginBottom: 0 }}>
                <label htmlFor="sub-risco-fonte" className="form-label">
                  Nível de risco da nova fonte
                </label>
                <select
                  id="sub-risco-fonte"
                  className="select"
                  value={nivelRisco}
                  onChange={(e) => setNivelRisco(e.target.value as NivelRiscoFonte)}
                >
                  <option value="baixo">Baixo</option>
                  <option value="medio">Médio</option>
                  <option value="alto">Alto</option>
                </select>
              </div>
            )}
          </div>

          <button type="submit" className="btn btn-primary" disabled={submetendo}>
            <UploadCloud size={17} aria-hidden="true" />
            {submetendo ? 'A guardar e analisar...' : 'Submeter conteúdo'}
          </button>
        </form>
      </div>
    </Layout>
  );
};
