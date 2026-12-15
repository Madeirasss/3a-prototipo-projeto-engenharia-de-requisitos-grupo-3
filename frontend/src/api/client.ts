/**
 * Cliente HTTP tipado da API REST do GIC (única interface de acesso aos dados — RI-08).
 * Formata erros claros em PT-PT com motivo e ação sugerida (RI-06).
 */

import type {
  AuditoriaItem,
  ConfiguracaoSistema,
  ConteudoDetalhe,
  ConteudoResumo,
  Fonte,
  Incoerencia,
  IndicadoresDirecao,
  InvalidacaoResponse,
  LoginResponse,
  NivelRiscoFonte,
  NotificacaoItem,
  OperacaoEdicaoResponse,
  Peca,
  PecasAfetadasResponse,
  PerfilNome,
  PublicacaoResponse,
  ResumoPublicoConteudo,
  ResumoPublicoPeca,
  SubmissaoResponse,
  Utilizador,
  VistaVerificacao,
} from '../types/api';

const TOKEN_STORAGE_KEY = 'gic_access_token';

export class ApiError extends Error {
  status: number;
  motivo: string;
  acaoSugerida: string;
  detalhesExtras?: Record<string, unknown>;

  constructor(
    status: number,
    motivo: string,
    acaoSugerida = '',
    detalhesExtras?: Record<string, unknown>
  ) {
    super(motivo);
    this.status = status;
    this.motivo = motivo;
    this.acaoSugerida = acaoSugerida;
    this.detalhesExtras = detalhesExtras;
  }
}

export function getToken(): string | null {
  return sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setToken(token: string | null): void {
  if (token) {
    sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export function getMediaUrl(conteudoId: string): string {
  const token = getToken();
  const q = token ? `?token=${encodeURIComponent(token)}` : '';
  return `/api/conteudos/${conteudoId}/ficheiro${q}`;
}

export function getOriginalCofreUrl(conteudoId: string): string {
  const token = getToken();
  const q = token ? `?token=${encodeURIComponent(token)}` : '';
  return `/api/conteudos/${conteudoId}/original-cofre${q}`;
}

async function request<T>(
  path: string,
  options: RequestInit & { auth?: boolean } = {}
): Promise<T> {
  const { auth = true, headers: customHeaders, ...rest } = options;
  const headers = new Headers(customHeaders);

  if (auth) {
    const token = getToken();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
  }

  if (!(rest.body instanceof FormData) && rest.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const resp = await fetch(path, { ...rest, headers });
  if (!resp.ok) {
    let motivo = `Pedido recusado (HTTP ${resp.status}).`;
    let acao = 'Verifique os dados enviados ou as suas permissões.';
    let extras: Record<string, unknown> | undefined;
    try {
      const data = (await resp.json()) as {
        detail?: string | { motivo?: string; acao_sugerida?: string; [k: string]: unknown };
      };
      if (typeof data.detail === 'string') {
        motivo = data.detail;
      } else if (data.detail && typeof data.detail === 'object') {
        motivo = data.detail.motivo ?? motivo;
        acao = data.detail.acao_sugerida ?? acao;
        extras = data.detail;
      }
    } catch {
      // mantém fallback limpo
    }
    throw new ApiError(resp.status, motivo, acao, extras);
  }

  if (resp.status === 204) {
    return undefined as T;
  }
  return (await resp.json()) as T;
}

export const api = {
  // Autenticação (RF-31 / UC-14)
  login: (email: string, password: string) =>
    request<LoginResponse>('/api/auth/login', {
      method: 'POST',
      auth: false,
      body: JSON.stringify({ email, password }),
    }),
  logout: () => request<{ mensagem: string }>('/api/auth/logout', { method: 'POST' }),
  me: () => request<Utilizador>('/api/auth/me'),

  // Fontes (RF-09)
  listarFontes: () => request<Fonte[]>('/api/fontes'),
  criarFonte: (nivel_risco: NivelRiscoFonte) =>
    request<Fonte>('/api/fontes', {
      method: 'POST',
      body: JSON.stringify({ nivel_risco }),
    }),

  // Conteúdos (RF-01, RF-10, RF-14, RF-18, RF-24, RF-25)
  listarConteudos: (params?: { estado?: string; suspeito?: string; pesquisa?: string }) => {
    const qs = new URLSearchParams();
    if (params?.estado) qs.set('estado', params.estado);
    if (params?.suspeito) qs.set('suspeito', params.suspeito);
    if (params?.pesquisa) qs.set('pesquisa', params.pesquisa);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<ConteudoResumo[]>(`/api/conteudos${suffix}`);
  },
  submeterConteudo: (formData: FormData) =>
    request<SubmissaoResponse>('/api/conteudos', { method: 'POST', body: formData }),
  obterConteudo: (id: string) => request<ConteudoDetalhe>(`/api/conteudos/${id}`),
  reanalisarIA: (id: string) =>
    request<ConteudoResumo>(`/api/conteudos/${id}/reanalisar`, { method: 'POST' }),

  // Verificação (RF-18, RF-19, RF-20, RF-21)
  abrirVerificacao: (id: string) =>
    request<VistaVerificacao>(`/api/conteudos/${id}/abrir-verificacao`, { method: 'POST' }),
  obterVerificacao: (id: string) => request<VistaVerificacao>(`/api/conteudos/${id}/verificacao`),
  explicarIncoerencia: (conteudoId: string, incId: string, explicacao: string) =>
    request<Incoerencia>(`/api/conteudos/${conteudoId}/incoerencias/${incId}/explicar`, {
      method: 'POST',
      body: JSON.stringify({ explicacao }),
    }),
  registarParecer: (
    id: string,
    payload: { decisao: 'aprovar' | 'rejeitar' | 'devolver'; motivo?: string; justificacao?: string }
  ) =>
    request<VistaVerificacao>(`/api/conteudos/${id}/parecer`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  reenviarFornecedor: (id: string, informacao_adicional: string) =>
    request<ConteudoResumo>(`/api/conteudos/${id}/reenviar`, {
      method: 'POST',
      body: JSON.stringify({ informacao_adicional }),
    }),

  // Edição e Derivados (RF-14, RF-15)
  registarOperacao: (id: string, formData: FormData) =>
    request<OperacaoEdicaoResponse>(`/api/conteudos/${id}/operacoes`, {
      method: 'POST',
      body: formData,
    }),

  // Invalidação e Peças Afetadas (RF-24, RF-25)
  invalidarConteudo: (id: string, motivo: string, confirmacao: boolean) =>
    request<InvalidacaoResponse>(`/api/conteudos/${id}/invalidar`, {
      method: 'POST',
      body: JSON.stringify({ motivo, confirmacao }),
    }),
  obterPecasAfetadas: (id: string) =>
    request<PecasAfetadasResponse>(`/api/conteudos/${id}/pecas-afetadas`),

  // Peças e Publicação (RF-23)
  listarPecas: () => request<Peca[]>('/api/pecas'),
  listarFornecedores: () => request<Utilizador[]>('/api/pecas/fornecedores-disponiveis'),
  criarPeca: (payload: { titulo: string; descricao?: string; participantes_ids: string[] }) =>
    request<Peca>('/api/pecas', { method: 'POST', body: JSON.stringify(payload) }),
  obterPeca: (id: string) => request<Peca>(`/api/pecas/${id}`),
  associarConteudoPeca: (pecaId: string, conteudo_id: string) =>
    request<Peca>(`/api/pecas/${pecaId}/conteudos`, {
      method: 'POST',
      body: JSON.stringify({ conteudo_id }),
    }),
  removerConteudoPeca: (pecaId: string, conteudoId: string) =>
    request<Peca>(`/api/pecas/${pecaId}/conteudos/${conteudoId}`, { method: 'DELETE' }),
  publicarPeca: (pecaId: string) =>
    request<PublicacaoResponse>(`/api/pecas/${pecaId}/publicar`, { method: 'POST' }),

  // Consulta pública SEM autenticação (RF-29, RF-30, RI-04)
  obterResumoPublicoConteudo: (id: string) =>
    request<ResumoPublicoConteudo>(`/api/publico/conteudos/${id}`, { auth: false }),
  obterResumoPublicoPeca: (id: string) =>
    request<ResumoPublicoPeca>(`/api/publico/pecas/${id}`, { auth: false }),
  listarPecasPublicas: () => request<ResumoPublicoPeca[]>('/api/publico/pecas', { auth: false }),

  // Administração (RF-31, RF-32, RF-33, RNF-16)
  adminListarUtilizadores: () => request<Utilizador[]>('/api/admin/utilizadores'),
  adminCriarUtilizador: (payload: {
    email: string;
    nome: string;
    password: string;
    perfil: PerfilNome;
  }) =>
    request<Utilizador>('/api/admin/utilizadores', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  adminAtualizarUtilizador: (
    id: string,
    payload: { perfil?: PerfilNome; ativo?: boolean; pseudonimizar?: boolean }
  ) =>
    request<Utilizador>(`/api/admin/utilizadores/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  adminListarConfiguracoes: () => request<ConfiguracaoSistema[]>('/api/admin/configuracoes'),
  adminAtualizarConfiguracao: (chave: string, valor: string) =>
    request<ConfiguracaoSistema>(`/api/admin/configuracoes/${chave}`, {
      method: 'PUT',
      body: JSON.stringify({ valor }),
    }),
  adminListarAuditoria: (acao?: string) => {
    const q = acao ? `?acao=${encodeURIComponent(acao)}` : '';
    return request<AuditoriaItem[]>(`/api/admin/auditoria${q}`);
  },

  // Notificações (RF-26)
  listarNotificacoes: () => request<NotificacaoItem[]>('/api/notificacoes'),
  marcarNotificacaoLida: (id: string) =>
    request<NotificacaoItem>(`/api/notificacoes/${id}/lida`, { method: 'PATCH' }),

  // Direção (RF-17 / RF-35, RNG-07)
  obterIndicadoresDirecao: (periodoDias = 30) =>
    request<IndicadoresDirecao>(`/api/direcao/indicadores?periodo_dias=${periodoDias}`),

  // Arquivo e reabertura (RF-15 / RF-17 / Secção 10.2)
  arquivarConteudo: (id: string) =>
    request<ConteudoResumo>(`/api/conteudos/${id}/arquivar`, { method: 'POST' }),
  reabrirConteudo: (id: string, justificacao_correcao: string) =>
    request<ConteudoResumo>(`/api/conteudos/${id}/reabrir`, {
      method: 'POST',
      body: JSON.stringify({ justificacao_correcao }),
    }),
  reutilizarConteudo: (
    id: string,
    payload: { titulo_derivado?: string; motivo_reutilizacao?: string } = {}
  ) =>
    request<Peca>(`/api/conteudos/${id}/reutilizar`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};
