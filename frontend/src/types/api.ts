/**
 * Tipos TypeScript estritos alinhados com o contrato OpenAPI da API GIC (RI-08).
 */

export type PerfilNome =
  | 'fornecedor'
  | 'editor_imagem'
  | 'verificador'
  | 'editor_responsavel'
  | 'administrador'
  | 'arquivo'
  | 'direcao';

export type EstadoConteudo =
  | 'Recebido'
  | 'Em análise IA'
  | 'Análise pendente'
  | 'Pendente de verificação'
  | 'Em verificação'
  | 'Devolvido ao fornecedor'
  | 'Aprovado'
  | 'Rejeitado'
  | 'Em edição'
  | 'Publicado'
  | 'Arquivado'
  | 'Bloqueado';

export type TipoMedia = 'imagem' | 'video' | 'audio' | 'texto';
export type OrigemDeclarada = 'captado' | 'alterado_ia' | 'gerado_ia' | 'nao_declarada';
export type ClassificacaoIA = 'captado' | 'alterado_ia' | 'gerado_ia';
export type NivelRiscoFonte = 'baixo' | 'medio' | 'alto';
export type EstadoPeca = 'rascunho' | 'publicada' | 'em_revisao';

export interface Utilizador {
  id: string;
  email: string;
  nome: string;
  perfil: PerfilNome;
  ativo: boolean;
  pseudonimizado: boolean;
  criado_em: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  sessao_id: string;
  expira_inatividade_minutos: number;
  utilizador: Utilizador;
}

export interface Fonte {
  id: string;
  pseudonimo: string;
  nivel_risco: NivelRiscoFonte;
  criado_em: string;
}

export interface AnaliseIA {
  id: string;
  probabilidade_ia: number;
  limiar_aplicado: number;
  classificacao: ClassificacaoIA;
  indicacao_textual: string;
  conteudo_sensivel: boolean;
  modelo_nome: string;
  modelo_versao: string;
  detalhes: Record<string, unknown>;
  duracao_ms: number;
  analisado_em: string;
}

export interface Operacao {
  id: string;
  ordem: number;
  tipo: string;
  autor_id: string | null;
  autor_nome: string | null;
  autor_sistema: string | null;
  data_hora: string;
  detalhes: Record<string, unknown>;
  hash_antes: string | null;
  hash_depois: string | null;
  registo_anterior_id: string | null;
  hash_anterior: string | null;
  hash_registo: string;
  assinatura: string;
}

export interface Incoerencia {
  id: string;
  tipo: string;
  gravidade: 'aviso' | 'critica';
  descricao: string;
  resolvida: boolean;
  explicacao_resolucao: string | null;
  detetada_em: string;
}

export interface ConteudoResumo {
  id: string;
  titulo: string;
  nome_ficheiro_original: string;
  tipo_media: TipoMedia;
  mime_type: string;
  tamanho_bytes: number;
  hash_sha256: string;
  data_captacao: string;
  local_captacao: string | null;
  local_geral: string | null;
  origem_declarada: OrigemDeclarada;
  estado: EstadoConteudo;
  suspeito: boolean;
  bloqueado_por_propagacao: boolean;
  fonte: Fonte | null;
  submetido_por_id: string;
  ultima_analise_ia: AnaliseIA | null;
  criado_em: string;
}

export interface DerivacaoResumo {
  conteudo_id: string;
  titulo: string;
  estado: EstadoConteudo;
  suspeito: boolean;
  nivel: number;
}

export interface ConteudoDetalhe extends ConteudoResumo {
  ferramenta_declarada: string | null;
  operacoes_previas_declaradas: string | null;
  motivo_bloqueio: string | null;
  bloqueado_por_id: string | null;
  bloqueado_em: string | null;
  armazenado_em_cofre: boolean;
  tem_original_cofre?: boolean;
  origens: DerivacaoResumo[];
  derivados: DerivacaoResumo[];
  operacoes: Operacao[];
  analises_ia: AnaliseIA[];
  incoerencias: Incoerencia[];
}

export interface SubmissaoResponse {
  duplicado: boolean;
  mensagem: string;
  estado_inicial: EstadoConteudo;
  conteudo: ConteudoResumo;
}

export interface VistaVerificacao {
  conteudo: ConteudoDetalhe;
  integridade_cadeia: {
    integra: boolean;
    total_registos: number;
    erros: string[];
  };
  exige_justificacao: boolean;
  pode_aprovar: boolean;
  motivos_bloqueio_aprovacao: string[];
  tempo_carregamento_ms: number;
}

export interface OperacaoEdicaoResponse {
  mensagem: string;
  operacao: Operacao;
  conteudo_original: ConteudoResumo;
  conteudo_derivado: ConteudoResumo | null;
}

export interface PecaConteudoItem {
  conteudo_id: string;
  titulo: string;
  tipo_media: TipoMedia;
  estado: EstadoConteudo;
  suspeito: boolean;
  bloqueado_por_propagacao: boolean;
  direto: boolean;
  associado_em: string;
}

export interface Peca {
  id: string;
  titulo: string;
  descricao: string | null;
  estado: EstadoPeca;
  responsavel_id: string;
  responsavel_nome: string;
  autorizado_por_id: string | null;
  publicado_em: string | null;
  criado_em: string;
  conteudos: PecaConteudoItem[];
  participantes: { utilizador_id: string; nome: string; email: string }[];
}

export interface PublicacaoResponse {
  mensagem: string;
  peca: Peca;
  resumos_publicos_gerados: number;
}

export interface PecaAfetada {
  peca_id: string;
  titulo: string;
  estado: EstadoPeca;
  responsavel_id: string;
  responsavel_nome: string;
  responsavel_email: string;
  publicado_em: string | null;
  conteudos_afetados_ids: string[];
}

export interface PecasAfetadasResponse {
  conteudo_origem_id: string;
  conteudo_origem_titulo: string;
  estado_origem: EstadoConteudo;
  total_derivados: number;
  derivados: DerivacaoResumo[];
  total_pecas_afetadas: number;
  total_pecas_publicadas_afetadas: number;
  pecas_afetadas: PecaAfetada[];
  duracao_ms: number;
}

export interface InvalidacaoResponse {
  mensagem: string;
  conteudo: ConteudoResumo;
  impacto: PecasAfetadasResponse;
  notificacoes_criadas: number;
}

export interface ResumoPublicoConteudo {
  conteudo_id: string;
  estado_publico: 'verificado' | 'retirado' | 'nao_verificado';
  titulo: string | null;
  tipo_media: TipoMedia | null;
  mensagem_estado: string;
  origem_geral: string | null;
  operacoes_gerais: string[];
  indicacao_ia: string | null;
  organizacao_responsavel: string;
  regiao_geral: string | null;
  publicado_em: string | null;
}

export interface ResumoPublicoPeca {
  peca_id: string;
  estado_publico: 'publicada' | 'nao_verificada';
  titulo: string;
  mensagem_estado: string;
  organizacao_responsavel: string;
  publicado_em: string | null;
  conteudos: ResumoPublicoConteudo[];
}

export interface ConfiguracaoSistema {
  chave: string;
  valor: string;
  descricao: string;
  atualizado_em: string;
}

export interface AuditoriaItem {
  id: number;
  data_hora: string;
  utilizador_id: string | null;
  perfil: string | null;
  acao: string;
  recurso: string | null;
  resultado: string;
  detalhes: Record<string, unknown>;
  ip_origem: string | null;
}

export interface NotificacaoItem {
  id: string;
  tipo: string;
  titulo: string;
  mensagem: string;
  conteudo_id: string | null;
  peca_id: string | null;
  lida: boolean;
  criado_em: string;
}

export interface IndicadoresDirecao {
  periodo_dias: number;
  desde: string;
  ate: string;
  gerado_em: string;
  adocao: {
    total_pecas: number;
    pecas_publicadas: number;
    pecas_rascunho: number;
    pecas_publicadas_com_origem: number;
    percentagem_adocao: number;
    meta_adocao_pct: number;
    cumpre_meta_adocao: boolean;
  };
  desempenho: {
    total_verificacoes_medidas: number;
    tempo_medio_verificacao_segundos: number | null;
    tempo_medio_verificacao_minutos: number | null;
    meta_verificacao_minutos: number;
    cumpre_meta_verificacao: boolean | null;
    total_analises_ia: number;
    tempo_medio_analise_ia_ms: number | null;
    tempo_medio_submissao_publicacao_horas: number | null;
    meta_rastreio_segundos: number;
  };
  conteudos: {
    total: number;
    total_submissoes: number;
    suspeitos: number;
    bloqueados: number;
    com_fonte_confidencial: number;
    em_cofre_sensivel: number;
    distribuicao_por_estado: { estado: string; total: number }[];
  };
}
