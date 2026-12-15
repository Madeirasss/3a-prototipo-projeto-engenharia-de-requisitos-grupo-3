import React from 'react';
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  Clock,
  Cpu,
  Edit3,
  Eye,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import type { ClassificacaoIA, EstadoConteudo, NivelRiscoFonte, OrigemDeclarada, PerfilNome } from '../types/api';

const ROTULOS_PERFIL: Record<PerfilNome, string> = {
  fornecedor: 'Jornalista',
  editor_imagem: 'Editor de imagem',
  verificador: 'Verificador',
  editor_responsavel: 'Editor responsável',
  administrador: 'Administrador',
  arquivo: 'Arquivo',
  direcao: 'Direção',
};

const ROTULOS_ORIGEM: Record<OrigemDeclarada, string> = {
  captado: 'Captado no terreno',
  alterado_ia: 'Alterado com IA',
  gerado_ia: 'Gerado por IA',
  nao_declarada: 'Origem não declarada',
};

const ROTULOS_RISCO: Record<NivelRiscoFonte, string> = {
  baixo: 'baixo',
  medio: 'médio',
  alto: 'alto',
};

const ROTULOS_OPERACAO: Record<string, string> = {
  submissao: 'Submissão inicial',
  analise_ia: 'Análise automática de IA',
  abertura_verificacao: 'Aberto para verificação',
  parecer_aprovado: 'Aprovado na verificação',
  parecer_rejeitado: 'Rejeitado na verificação',
  parecer_devolvido: 'Devolvido ao jornalista',
  reenvio_fornecedor: 'Informação reenviada',
  recorte: 'Recorte de imagem',
  ajuste: 'Ajuste visual',
  conversao: 'Conversão de formato',
  upload_derivado: 'Nova versão editada',
  metadados: 'Atualização de metadados',
  autorizacao_publicacao: 'Publicação autorizada',
  arquivamento: 'Arquivado',
  invalidacao: 'Conteúdo invalidado e bloqueado',
  propagacao_suspeito: 'Sinalizado por origem bloqueada',
  reabertura: 'Reaberto para verificação',
  desfoque_sistema: 'Desfoque automático de privacidade (cofre cifrado)',
};

export function formatarPerfil(perfil: PerfilNome): string {
  return ROTULOS_PERFIL[perfil] ?? perfil;
}

export function formatarNivelRisco(risco: NivelRiscoFonte): string {
  return ROTULOS_RISCO[risco] ?? risco;
}

export function formatarOrigem(origem: OrigemDeclarada): string {
  return ROTULOS_ORIGEM[origem] ?? origem;
}

export function formatarTipoOperacao(tipo: string): string {
  return ROTULOS_OPERACAO[tipo] ?? tipo;
}

export function iniciaisNome(nome: string): string {
  const limpo = nome.split('(')[0].trim();
  const partes = limpo.split(/\s+/).filter(Boolean);
  if (partes.length === 0) return '';
  if (partes.length === 1) return partes[0].slice(0, 2).toUpperCase();
  return `${partes[0][0] ?? ''}${partes[partes.length - 1][0] ?? ''}`.toUpperCase();
}

export function formatarData(iso: string | null | undefined): string {
  if (!iso) return 'Sem registo';
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleString('pt-PT', { dateStyle: 'short', timeStyle: 'short' });
}

export const BadgeEstado: React.FC<{ estado: EstadoConteudo }> = ({ estado }) => {
  switch (estado) {
    case 'Aprovado':
    case 'Publicado':
      return (
        <span className="badge badge-success">
          <CheckCircle2 size={13} aria-hidden="true" />
          {estado}
        </span>
      );
    case 'Bloqueado':
    case 'Rejeitado':
      return (
        <span className="badge badge-danger">
          <Ban size={13} aria-hidden="true" />
          {estado}
        </span>
      );
    case 'Análise pendente':
    case 'Devolvido ao fornecedor':
    case 'Pendente de verificação':
      return (
        <span className="badge badge-warn">
          <Clock size={13} aria-hidden="true" />
          {estado}
        </span>
      );
    case 'Em verificação':
      return (
        <span className="badge badge-info">
          <Eye size={13} aria-hidden="true" />
          {estado}
        </span>
      );
    case 'Em edição':
      return (
        <span className="badge badge-info">
          <Edit3 size={13} aria-hidden="true" />
          {estado}
        </span>
      );
    default:
      return (
        <span className="badge badge-neutral">
          <Clock size={13} aria-hidden="true" />
          {estado}
        </span>
      );
  }
};

/**
 * Distinção explícita com texto (e não só cor) de material captado, alterado e gerado por IA (RI-02).
 */
export const BadgeClassificacaoIA: React.FC<{
  classificacao: ClassificacaoIA;
  texto?: string;
}> = ({ classificacao, texto }) => {
  if (classificacao === 'gerado_ia') {
    return (
      <span className="badge badge-danger">
        <Cpu size={13} aria-hidden="true" />
        {texto ?? 'Gerado por IA'}
      </span>
    );
  }
  if (classificacao === 'alterado_ia') {
    return (
      <span className="badge badge-warn">
        <AlertTriangle size={13} aria-hidden="true" />
        {texto ?? 'Alterado por IA'}
      </span>
    );
  }
  return (
    <span className="badge badge-success">
      <ShieldCheck size={13} aria-hidden="true" />
      {texto ?? 'Captado (sem indícios de IA)'}
    </span>
  );
};

export const BadgeSuspeito: React.FC<{ suspeito: boolean }> = ({ suspeito }) => {
  if (!suspeito) return null;
  return (
    <span className="badge badge-suspeito" role="status">
      <span className="pulse-dot" aria-hidden="true" />
      <ShieldAlert size={13} aria-hidden="true" />
      Suspeito: revisão humana
    </span>
  );
};
