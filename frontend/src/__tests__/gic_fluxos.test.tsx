/**
 * Testes automatizados de componentes e fluxos frontend (Vitest + Testing Library).
 * Rastreabilidade: RF-18, RF-23, RF-24, RF-29, RF-30, RF-31, RI-01, RI-02, RI-04, RI-05, RNF-14, RNF-17.
 */

import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AuthProvider } from '../auth/AuthContext';
import { App } from '../App';
import { BadgeClassificacaoIA, BadgeSuspeito } from '../components/Badges';
import { ModalInvalidacao } from '../components/ModalInvalidacao';
import { LoginPage } from '../pages/LoginPage';
import { DirecaoPage } from '../pages/DirecaoPage';
import { EdicaoPage } from '../pages/EdicaoPage';
import { PecasAfetadasPage } from '../pages/PecasAfetadasPage';
import { ResumoPublicoPage } from '../pages/ResumoPublicoPage';
import { SubmeterPage } from '../pages/SubmeterPage';
import { VerificacaoPage } from '../pages/VerificacaoPage';

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe('RI-02: distinção textual de IA e destaque de Suspeito', () => {
  it('apresenta texto explícito para material captado, alterado e gerado por IA', () => {
    render(
      <div>
        <BadgeClassificacaoIA classificacao="captado" />
        <BadgeClassificacaoIA classificacao="alterado_ia" />
        <BadgeClassificacaoIA classificacao="gerado_ia" />
        <BadgeSuspeito suspeito={true} />
      </div>
    );

    expect(screen.getByText(/Captado/i)).toBeInTheDocument();
    expect(screen.getByText(/Alterado por IA/i)).toBeInTheDocument();
    expect(screen.getByText(/Gerado por IA/i)).toBeInTheDocument();
    expect(screen.getByText(/Suspeito/i)).toBeInTheDocument();
  });
});

describe('RF-31 / RNF-17: ecrã de autenticação interna em PT-PT', () => {
  it('exibe formulário de login, políticas de segurança e ligação pública sem conta', async () => {
    render(
      <AuthProvider>
        <MemoryRouter>
          <LoginPage />
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByRole('heading', { name: /Iniciar sessão/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Endereço de e-mail/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Palavra-passe/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Consulta pública sem conta/i })).toHaveAttribute(
      'href',
      '/publico'
    );
  });

  it('envia para login quem tentar entrar na área reservada sem sessão', async () => {
    window.history.replaceState({}, '', '/admin');
    render(<App />);

    expect(await screen.findByRole('heading', { name: /Iniciar sessão/i })).toBeInTheDocument();
  });

  it('reutiliza uma sessão válida ao voltar do portal público para a área de administração', async () => {
    const user = userEvent.setup();
    sessionStorage.setItem('gic_access_token', 'token-admin');
    window.history.replaceState({}, '', '/publico');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(async (url: string) => {
        if (url === '/api/auth/me') {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              id: 'u-admin',
              email: 'admin@gic.pt',
              nome: 'Filipe Costa',
              perfil: 'administrador',
              ativo: true,
              pseudonimizado: false,
              criado_em: '2026-11-27T10:00:00Z',
            }),
          };
        }
        return { ok: true, status: 200, json: async () => [] };
      })
    );

    render(<App />);

    await user.click(await screen.findByRole('link', { name: /Voltar à área interna/i }));
    expect(await screen.findByRole('heading', { name: 'Administração' })).toBeInTheDocument();
  });

  it('redireciona da página de login se a sessão já estiver válida', async () => {
    sessionStorage.setItem('gic_access_token', 'token-admin');
    window.history.replaceState({}, '', '/login');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(async (url: string) => {
        if (url === '/api/auth/me') {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              id: 'u-admin',
              email: 'admin@gic.pt',
              nome: 'Filipe Costa',
              perfil: 'administrador',
              ativo: true,
              pseudonimizado: false,
              criado_em: '2026-11-27T10:00:00Z',
            }),
          };
        }
        return { ok: true, status: 200, json: async () => [] };
      })
    );

    render(<App />);

    expect(await screen.findByRole('heading', { name: 'Administração' })).toBeInTheDocument();
  });
});

describe('RF-18 / RI-01: vista única do verificador', () => {
  it('apresenta origem, pseudónimo, análise IA, cadeia íntegra e ações de parecer numa só página', async () => {
    sessionStorage.setItem('gic_access_token', 'token-teste');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(async (url: string) => {
        if (url === '/api/auth/me') {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              id: 'u-verif',
              email: 'verificador@gic.pt',
              nome: 'Diogo Pereira',
              perfil: 'verificador',
              ativo: true,
              pseudonimizado: false,
              criado_em: '2026-11-27T10:00:00Z',
            }),
          };
        }
        return {
          ok: true,
          status: 200,
          json: async () => ({
            conteudo: {
              id: 'c-1',
              titulo: 'Fotografia Porto Funchal',
              nome_ficheiro_original: 'porto.jpg',
              tipo_media: 'imagem',
              mime_type: 'image/jpeg',
              tamanho_bytes: 10240,
              hash_sha256: 'a'.repeat(64),
              data_captacao: '2026-11-27T09:00:00Z',
              local_captacao: 'Cais 8, Funchal',
              local_geral: 'Funchal, Madeira',
              origem_declarada: 'captado',
              ferramenta_declarada: null,
              operacoes_previas_declaradas: null,
              estado: 'Em verificação',
              suspeito: false,
              bloqueado_por_propagacao: false,
              motivo_bloqueio: null,
              bloqueado_por_id: null,
              bloqueado_em: null,
              armazenado_em_cofre: false,
              fonte: {
                id: 'f-1',
                pseudonimo: 'Fonte-7F3A',
                nivel_risco: 'alto',
                criado_em: '2026-11-27T08:00:00Z',
              },
              submetido_por_id: 'u-j1',
              ultima_analise_ia: {
                id: 'ia-1',
                probabilidade_ia: 0.12,
                limiar_aplicado: 0.5,
                classificacao: 'captado',
                indicacao_textual: 'Captado (sem indícios de IA)',
                conteudo_sensivel: false,
                modelo_nome: 'Ateeqq/ai-vs-human-image-detector',
                modelo_versao: '60e824069169',
                detalhes: {},
                duracao_ms: 420,
                analisado_em: '2026-11-27T09:05:00Z',
              },
              criado_em: '2026-11-27T09:05:00Z',
              origens: [],
              derivados: [],
              operacoes: [
                {
                  id: 'op-1',
                  ordem: 1,
                  tipo: 'submissao',
                  autor_id: 'u-j1',
                  autor_nome: 'Ana Silva',
                  autor_sistema: null,
                  data_hora: '2026-11-27T09:05:00Z',
                  detalhes: {},
                  hash_antes: null,
                  hash_depois: 'a'.repeat(64),
                  registo_anterior_id: null,
                  hash_anterior: null,
                  hash_registo: 'b'.repeat(64),
                  assinatura: 'sig',
                },
              ],
              analises_ia: [],
              incoerencias: [],
            },
            integridade_cadeia: { integra: true, total_registos: 1, erros: [] },
            exige_justificacao: false,
            pode_aprovar: true,
            motivos_bloqueio_aprovacao: [],
            tempo_carregamento_ms: 18,
          }),
        };
      })
    );

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/conteudos/c-1/verificar']}>
          <Routes>
            <Route path="/conteudos/:id/verificar" element={<VerificacaoPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByText(/Fotografia Porto Funchal/i)).toBeInTheDocument();
    expect(screen.getByText(/Fonte-7F3A/i)).toBeInTheDocument();
    expect(screen.getByText(/Cadeia íntegra \(1 registos\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Probabilidade IA: 12%/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Aprovar conteúdo/i })).toBeEnabled();
    expect(screen.getByRole('tab', { name: /Devolver/i })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /Rejeitar/i })).toBeInTheDocument();
  });
});

describe('RF-24 / RI-05: modal de confirmação explícita e motivo obrigatório', () => {
  it('mantém o botão de bloqueio desativado até indicar motivo e confirmação explícita', async () => {
    const user = userEvent.setup();
    const onConfirmar = vi.fn();

    render(
      <ModalInvalidacao
        aberto={true}
        tituloConteudo="Fotografia de Teste"
        carregando={false}
        onCancelar={vi.fn()}
        onConfirmar={onConfirmar}
      />
    );

    const botao = screen.getByRole('button', { name: /Confirmar bloqueio imediato/i });
    expect(botao).toBeDisabled();

    await user.type(screen.getByLabelText(/Motivo da invalidação/i), 'Conteúdo falso confirmado');
    expect(botao).toBeDisabled();

    await user.click(screen.getByRole('checkbox'));
    expect(botao).toBeEnabled();

    await user.click(botao);
    expect(onConfirmar).toHaveBeenCalledWith('Conteúdo falso confirmado');
  });
});

describe('RF-29 / RF-30 / RI-04 / RNF-14: página pública sem login', () => {
  it('apresenta origem, indicação de IA e organização sem identidades', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          conteudo_id: '11111111-1111-1111-1111-111111111111',
          estado_publico: 'verificado',
          titulo: 'Reportagem Porto do Funchal',
          tipo_media: 'imagem',
          mensagem_estado: 'Origem verificada e publicada pela redação.',
          origem_geral: 'Recebido de fonte confidencial verificada pela redação',
          operacoes_gerais: ['Recolha e registo inicial', 'Recorte de enquadramento'],
          indicacao_ia: 'Captado (sem indícios de IA)',
          organizacao_responsavel: 'Redação GIC',
          regiao_geral: 'Funchal, Região Autónoma da Madeira',
          publicado_em: '2026-11-27T12:00:00Z',
        }),
      })
    );

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/publico/conteudos/11111111-1111-1111-1111-111111111111']}>
          <Routes>
            <Route path="/publico/conteudos/:id" element={<ResumoPublicoPage modo="conteudo" />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByText(/Origem verificada pela redação/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Recebido de fonte confidencial verificada pela redação/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Captado \(sem indícios de IA\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Redação GIC/i)).toBeInTheDocument();
    expect(screen.queryByText(/Fonte-/i)).not.toBeInTheDocument();
  });

  it('mostra aviso claro quando um conteúdo foi retirado (RF-30)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          conteudo_id: '22222222-2222-2222-2222-222222222222',
          estado_publico: 'retirado',
          titulo: null,
          tipo_media: 'imagem',
          mensagem_estado:
            'Conteúdo retirado: este material foi bloqueado pela redação por não cumprir os critérios de integridade.',
          origem_geral: null,
          operacoes_gerais: [],
          indicacao_ia: null,
          organizacao_responsavel: 'Redação GIC',
          regiao_geral: null,
          publicado_em: null,
        }),
      })
    );

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/publico/conteudos/22222222-2222-2222-2222-222222222222']}>
          <Routes>
            <Route path="/publico/conteudos/:id" element={<ResumoPublicoPage modo="conteudo" />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByText(/Conteúdo retirado pela redação/i)).toBeInTheDocument();
  });
});

describe('RF-14: estúdio de edição adapta opções ao tipo de média', () => {
  it('seleciona carregamento de derivado para vídeos aprovados', async () => {
    sessionStorage.setItem('gic_access_token', 'token-editor');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(async (url: string) => {
        if (url === '/api/auth/me') {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              id: 'u-ed',
              email: 'editor.imagem@gic.pt',
              nome: 'Carla Mendes',
              perfil: 'editor_imagem',
              ativo: true,
              pseudonimizado: false,
              criado_em: '2026-11-27T10:00:00Z',
            }),
          };
        }
        return {
          ok: true,
          status: 200,
          json: async () => ({
            id: 'v-1',
            titulo: 'Reportagem Vídeo Terreno',
            nome_ficheiro_original: 'reportagem.mp4',
            tipo_media: 'video',
            mime_type: 'video/mp4',
            tamanho_bytes: 20480,
            hash_sha256: 'c'.repeat(64),
            data_captacao: '2026-11-27T09:00:00Z',
            local_captacao: null,
            local_geral: 'Funchal',
            origem_declarada: 'captado',
            estado: 'Aprovado',
            suspeito: false,
            bloqueado_por_propagacao: false,
            fonte: null,
            submetido_por_id: 'u-j1',
            ultima_analise_ia: null,
            criado_em: '2026-11-27T09:05:00Z',
            origens: [],
            derivados: [],
            operacoes: [],
            analises_ia: [],
            incoerencias: [],
          }),
        };
      })
    );

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/conteudos/v-1/editar']}>
          <Routes>
            <Route path="/conteudos/:id/editar" element={<EdicaoPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    const selectOperacao = (await screen.findByLabelText(/Tipo de operação/i)) as HTMLSelectElement;
    expect(selectOperacao.value).toBe('upload_derivado');
    expect(screen.queryByRole('option', { name: /Recorte no servidor/i })).not.toBeInTheDocument();
  });
});

describe('RF-17 / RNG-07: painel de indicadores agregados da Direção', () => {
  it('apresenta taxa de adoção, tempo médio de verificação e distribuição sem expor dados individuais', async () => {
    sessionStorage.setItem('gic_access_token', 'token-direcao');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(async (url: string) => {
        if (url === '/api/auth/me') {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              id: 'u-dir',
              email: 'direcao@gic.pt',
              nome: 'Henrique Alves',
              perfil: 'direcao',
              ativo: true,
              pseudonimizado: false,
              criado_em: '2026-11-27T10:00:00Z',
            }),
          };
        }
        return {
          ok: true,
          status: 200,
          json: async () => ({
            periodo_dias: 30,
            desde: '2026-11-11T17:00:00Z',
            ate: '2026-12-11T17:00:00Z',
            gerado_em: '2026-12-11T17:00:00Z',
            adocao: {
              total_pecas: 5,
              pecas_publicadas: 4,
              pecas_rascunho: 1,
              pecas_publicadas_com_origem: 4,
              percentagem_adocao: 100,
              meta_adocao_pct: 90,
              cumpre_meta_adocao: true,
            },
            desempenho: {
              total_verificacoes_medidas: 6,
              tempo_medio_verificacao_segundos: 95,
              tempo_medio_verificacao_minutos: 1.58,
              meta_verificacao_minutos: 5,
              cumpre_meta_verificacao: true,
              total_analises_ia: 12,
              tempo_medio_analise_ia_ms: 420,
              tempo_medio_submissao_publicacao_horas: 6.5,
              meta_rastreio_segundos: 60,
            },
            conteudos: {
              total: 14,
              total_submissoes: 8,
              suspeitos: 2,
              bloqueados: 1,
              com_fonte_confidencial: 5,
              em_cofre_sensivel: 1,
              distribuicao_por_estado: [
                { estado: 'Publicado', total: 6 },
                { estado: 'Pendente de verificação', total: 3 },
              ],
            },
          }),
        };
      })
    );

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/direcao']}>
          <Routes>
            <Route path="/direcao" element={<DirecaoPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    expect(
      await screen.findByRole('heading', { name: /Indicadores de adoção e desempenho/i })
    ).toBeInTheDocument();
    expect(screen.getByText('100%')).toBeInTheDocument();
    expect(screen.getByText('1.58 min')).toBeInTheDocument();
    expect(screen.getByText('420 ms')).toBeInTheDocument();
    expect(screen.getByText(/Menor privilégio ativo/i)).toBeInTheDocument();
    expect(screen.queryByText(/Fonte-/i)).not.toBeInTheDocument();
  });
});

describe('RF-05 / RF-11: opção de cofre sensível na submissão', () => {
  it('permite assinalar conteúdo sensível para proteção em cofre cifrado', async () => {
    sessionStorage.setItem('gic_access_token', 'token-forn');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(async (url: string) => {
        if (url === '/api/auth/me') {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              id: 'u-j1',
              email: 'jornalista1@gic.pt',
              nome: 'Ana Silva',
              perfil: 'fornecedor',
              ativo: true,
              pseudonimizado: false,
              criado_em: '2026-11-27T10:00:00Z',
            }),
          };
        }
        return { ok: true, status: 200, json: async () => [] };
      })
    );

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/submeter']}>
          <Routes>
            <Route path="/submeter" element={<SubmeterPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    const checkbox = await screen.findByRole('checkbox', { name: /Conteúdo sensível/i });
    expect(checkbox).not.toBeChecked();
    await userEvent.click(checkbox);
    expect(checkbox).toBeChecked();
  });
});

describe('RF-17 / Secção 10.2: reabertura de conteúdo bloqueado', () => {
  it('apresenta formulário de registo corretivo para reabrir conteúdo Bloqueado', async () => {
    sessionStorage.setItem('gic_access_token', 'token-verif');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(async (url: string) => {
        if (url === '/api/auth/me') {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              id: 'u-verif',
              email: 'verificador@gic.pt',
              nome: 'Diogo Pereira',
              perfil: 'verificador',
              ativo: true,
              pseudonimizado: false,
              criado_em: '2026-11-27T10:00:00Z',
            }),
          };
        }
        if (url.endsWith('/pecas-afetadas')) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              conteudo_origem_id: 'c-bloq',
              conteudo_origem_titulo: 'Imagem Bloqueada Teste',
              estado_origem: 'Bloqueado',
              total_derivados: 0,
              derivados: [],
              total_pecas_afetadas: 0,
              total_pecas_publicadas_afetadas: 0,
              pecas_afetadas: [],
              duracao_ms: 2,
            }),
          };
        }
        return {
          ok: true,
          status: 200,
          json: async () => ({
            id: 'c-bloq',
            titulo: 'Imagem Bloqueada Teste',
            nome_ficheiro_original: 'bloq.jpg',
            tipo_media: 'imagem',
            mime_type: 'image/jpeg',
            tamanho_bytes: 1024,
            hash_sha256: 'd'.repeat(64),
            data_captacao: '2026-11-27T09:00:00Z',
            local_captacao: 'Funchal',
            local_geral: 'Madeira',
            origem_declarada: 'captado',
            estado: 'Bloqueado',
            suspeito: true,
            bloqueado_por_propagacao: false,
            motivo_bloqueio: 'Erro de registo inicial',
            bloqueado_por_id: 'u-verif',
            bloqueado_em: '2026-11-27T10:00:00Z',
            armazenado_em_cofre: false,
            fonte: null,
            submetido_por_id: 'u-j1',
            ultima_analise_ia: null,
            criado_em: '2026-11-27T09:00:00Z',
            origens: [],
            derivados: [],
            operacoes: [],
            analises_ia: [],
            incoerencias: [],
          }),
        };
      })
    );

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/conteudos/c-bloq/afetadas']}>
          <Routes>
            <Route path="/conteudos/:id/afetadas" element={<PecasAfetadasPage />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByText(/Reabrir conteúdo após correção/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Reabrir para verificação/i })).toBeInTheDocument();
  });
});
