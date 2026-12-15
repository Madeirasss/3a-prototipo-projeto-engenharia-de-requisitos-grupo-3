import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Crop } from 'lucide-react';
import { api, ApiError, getMediaUrl } from '../api/client';
import { BadgeEstado } from '../components/Badges';
import { Layout } from '../components/Layout';
import type { ConteudoDetalhe, OperacaoEdicaoResponse } from '../types/api';

export const EdicaoPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [conteudo, setConteudo] = useState<ConteudoDetalhe | null>(null);
  const [tipoOperacao, setTipoOperacao] = useState<
    'recorte' | 'ajuste' | 'conversao' | 'upload_derivado' | 'metadados'
  >('recorte');
  const [tituloDerivado, setTituloDerivado] = useState('');
  const [descricao, setDescricao] = useState('Recorte editorial para publicação');
  const [cropX, setCropX] = useState('20');
  const [cropY, setCropY] = useState('20');
  const [cropW, setCropW] = useState('300');
  const [cropH, setCropH] = useState('200');
  const [brilho, setBrilho] = useState('1.15');
  const [cinzentos, setCinzentos] = useState(false);
  const [formatoDestino, setFormatoDestino] = useState('png');
  const [novoLocalGeral, setNovoLocalGeral] = useState('');
  const [ficheiroNovo, setFicheiroNovo] = useState<File | null>(null);

  const [erro, setErro] = useState<string | null>(null);
  const [resultado, setResultado] = useState<OperacaoEdicaoResponse | null>(null);
  const [submetendo, setSubmetendo] = useState(false);

  useEffect(() => {
    if (!id) return;
    api
      .obterConteudo(id)
      .then((c) => {
        setConteudo(c);
        if (c.tipo_media === 'video') {
          setTipoOperacao('upload_derivado');
          setTituloDerivado(`${c.titulo} (editado)`);
          setDescricao('Nova versão editada do vídeo');
        } else {
          setTituloDerivado(`${c.titulo} (recorte)`);
        }
        setNovoLocalGeral(c.local_geral ?? '');
      })
      .catch((err) => {
        if (err instanceof ApiError) setErro(err.motivo);
      });
  }, [id]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id) return;
    setErro(null);
    setResultado(null);
    setSubmetendo(true);
    try {
      const fd = new FormData();
      fd.append('tipo_operacao', tipoOperacao);
      fd.append('descricao', descricao);
      if (tituloDerivado.trim()) fd.append('titulo_derivado', tituloDerivado.trim());

      if (tipoOperacao === 'recorte') {
        fd.append('crop_x', cropX);
        fd.append('crop_y', cropY);
        fd.append('crop_w', cropW);
        fd.append('crop_h', cropH);
      } else if (tipoOperacao === 'ajuste') {
        fd.append('ajuste_brilho', brilho);
        fd.append('escala_cinzentos', String(cinzentos));
      } else if (tipoOperacao === 'conversao') {
        fd.append('formato_destino', formatoDestino);
      } else if (tipoOperacao === 'metadados') {
        fd.append('novo_local_geral', novoLocalGeral);
      } else if (tipoOperacao === 'upload_derivado' && ficheiroNovo) {
        fd.append('novo_ficheiro', ficheiroNovo);
      }

      const res = await api.registarOperacao(id, fd);
      setResultado(res);
      const atualizado = await api.obterConteudo(id);
      setConteudo(atualizado);
    } catch (err) {
      if (err instanceof ApiError) setErro(`${err.motivo} ${err.acaoSugerida}`.trim());
    } finally {
      setSubmetendo(false);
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
          <h1 className="page-title">Editar conteúdo</h1>
          <p className="page-subtitle">
            Gera um novo ficheiro derivado ligado ao original. O derivado segue para verificação.
          </p>
        </div>
      </div>

      {erro && (
        <div className="alert alert-danger" role="alert">
          {erro}
        </div>
      )}

      {resultado && (
        <div className="alert alert-success" role="status">
          <div className="row-wrap" style={{ marginBottom: '0.4rem' }}>
            <CheckCircle2 size={18} aria-hidden="true" />
            <strong>{resultado.mensagem}</strong>
          </div>
          {resultado.conteudo_derivado && (
            <div className="row-wrap" style={{ marginTop: '0.35rem' }}>
              <span>
                Derivado criado: <strong>{resultado.conteudo_derivado.titulo}</strong>
              </span>
              <BadgeEstado estado={resultado.conteudo_derivado.estado} />
            </div>
          )}
        </div>
      )}

      {conteudo && (
        <div className="grid-2">
          <section className="card">
            <div className="row-between" style={{ marginBottom: '0.85rem' }}>
              <h2 className="card-title" style={{ margin: 0 }}>
                {conteudo.titulo}
              </h2>
              <BadgeEstado estado={conteudo.estado} />
            </div>
            {conteudo.estado !== 'Bloqueado' && (
              <div className="media-frame" style={{ marginBottom: '0.85rem' }}>
                {conteudo.tipo_media === 'video' ? (
                  <video className="media-preview" controls src={getMediaUrl(conteudo.id)}>
                    O seu navegador não suporta vídeo MP4.
                  </video>
                ) : (
                  <img
                    className="media-preview"
                    src={getMediaUrl(conteudo.id)}
                    alt={conteudo.titulo}
                  />
                )}
              </div>
            )}
            <div className="hash-chip">SHA-256: {conteudo.hash_sha256}</div>
          </section>

          <form className="card" onSubmit={handleSubmit}>
            <h2 className="card-title">
              <Crop size={18} color="#4f46e5" aria-hidden="true" />
              Operação de edição
            </h2>

            {conteudo.estado !== 'Aprovado' && (
              <div className="alert alert-warn" role="status">
                Apenas conteúdos no estado <strong>Aprovado</strong> podem receber operações de
                edição (estado atual: {conteudo.estado}).
              </div>
            )}

            <div className="form-group">
              <label htmlFor="ed-tipo" className="form-label">
                Tipo de operação
              </label>
              <select
                id="ed-tipo"
                className="select"
                value={tipoOperacao}
                onChange={(e) =>
                  setTipoOperacao(
                    e.target.value as
                      | 'recorte'
                      | 'ajuste'
                      | 'conversao'
                      | 'upload_derivado'
                      | 'metadados'
                  )
                }
              >
                {conteudo.tipo_media === 'imagem' && (
                  <>
                    <option value="recorte">Recorte no servidor</option>
                    <option value="ajuste">Ajuste de brilho ou cinzentos</option>
                    <option value="conversao">Conversão de formato (JPG ou PNG)</option>
                  </>
                )}
                <option value="upload_derivado">Carregar novo ficheiro editado</option>
                <option value="metadados">Atualizar apenas metadados</option>
              </select>
              {conteudo.tipo_media === 'video' && (
                <span className="form-hint">
                  Para vídeos, carregue a nova versão editada ou atualize apenas metadados.
                </span>
              )}
            </div>

            <div className="form-group">
              <label htmlFor="ed-titulo" className="form-label">
                Título do derivado
              </label>
              <input
                id="ed-titulo"
                className="input"
                value={tituloDerivado}
                onChange={(e) => setTituloDerivado(e.target.value)}
              />
            </div>

            <div className="form-group">
              <label htmlFor="ed-desc" className="form-label">
                Descrição da edição
              </label>
              <input
                id="ed-desc"
                className="input"
                value={descricao}
                onChange={(e) => setDescricao(e.target.value)}
                required
              />
            </div>

            {tipoOperacao === 'recorte' && (
              <div className="grid-2">
                <div className="form-group">
                  <label htmlFor="crop-x" className="form-label">
                    Início X (px)
                  </label>
                  <input
                    id="crop-x"
                    type="number"
                    min={0}
                    className="input"
                    value={cropX}
                    onChange={(e) => setCropX(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="crop-y" className="form-label">
                    Início Y (px)
                  </label>
                  <input
                    id="crop-y"
                    type="number"
                    min={0}
                    className="input"
                    value={cropY}
                    onChange={(e) => setCropY(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="crop-w" className="form-label">
                    Largura (px)
                  </label>
                  <input
                    id="crop-w"
                    type="number"
                    min={1}
                    className="input"
                    value={cropW}
                    onChange={(e) => setCropW(e.target.value)}
                  />
                </div>
                <div className="form-group">
                  <label htmlFor="crop-h" className="form-label">
                    Altura (px)
                  </label>
                  <input
                    id="crop-h"
                    type="number"
                    min={1}
                    className="input"
                    value={cropH}
                    onChange={(e) => setCropH(e.target.value)}
                  />
                </div>
              </div>
            )}

            {tipoOperacao === 'ajuste' && (
              <div>
                <div className="form-group">
                  <label htmlFor="ed-brilho" className="form-label">
                    Brilho (0.2 a 2.5)
                  </label>
                  <input
                    id="ed-brilho"
                    type="number"
                    step="0.05"
                    min={0.2}
                    max={2.5}
                    className="input"
                    value={brilho}
                    onChange={(e) => setBrilho(e.target.value)}
                  />
                </div>
                <label className="row-wrap" style={{ marginBottom: '0.9rem', fontWeight: 600 }}>
                  <input
                    type="checkbox"
                    checked={cinzentos}
                    onChange={(e) => setCinzentos(e.target.checked)}
                  />
                  <span>Converter para preto e branco</span>
                </label>
              </div>
            )}

            {tipoOperacao === 'conversao' && (
              <div className="form-group">
                <label htmlFor="ed-fmt" className="form-label">
                  Formato final
                </label>
                <select
                  id="ed-fmt"
                  className="select"
                  value={formatoDestino}
                  onChange={(e) => setFormatoDestino(e.target.value)}
                >
                  <option value="png">PNG</option>
                  <option value="jpg">JPEG</option>
                </select>
              </div>
            )}

            {tipoOperacao === 'upload_derivado' && (
              <div className="form-group">
                <label htmlFor="ed-file" className="form-label">
                  Novo ficheiro editado
                </label>
                <input
                  id="ed-file"
                  type="file"
                  className="input"
                  onChange={(e) => setFicheiroNovo(e.target.files?.[0] ?? null)}
                  required
                />
              </div>
            )}

            {tipoOperacao === 'metadados' && (
              <div className="form-group">
                <label htmlFor="ed-local" className="form-label">
                  Região pública atualizada
                </label>
                <input
                  id="ed-local"
                  className="input"
                  value={novoLocalGeral}
                  onChange={(e) => setNovoLocalGeral(e.target.value)}
                />
              </div>
            )}

            <button type="submit" className="btn btn-primary" disabled={submetendo}>
              {submetendo ? 'A processar...' : 'Registar edição'}
            </button>
          </form>
        </div>
      )}
    </Layout>
  );
};
