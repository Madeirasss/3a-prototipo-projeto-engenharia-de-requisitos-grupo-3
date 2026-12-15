import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import { DirecaoPage } from '../pages/DirecaoPage';

vi.mock('../auth/AuthContext', () => ({
  useAuth: () => ({
    utilizador: {
      id: 'direcao',
      email: 'direcao@gic.pt',
      nome: 'Henrique Alves',
      perfil: 'direcao',
      ativo: true,
      pseudonimizado: false,
      criado_em: '2026-12-01T10:00:00Z',
    },
    sair: vi.fn(),
  }),
}));

afterEach(() => {
  vi.restoreAllMocks();
});

describe('RF-35: painel agregado da Direção', () => {
  it('apresenta métricas agregadas e carrega o período escolhido', async () => {
    const obterIndicadores = vi.spyOn(api, 'obterIndicadoresDirecao').mockResolvedValue({
      periodo_dias: 30,
      desde: '2026-11-12T10:00:00Z',
      ate: '2026-12-12T10:00:00Z',
      gerado_em: '2026-12-12T10:00:00Z',
      adocao: {
        total_pecas: 5,
        pecas_publicadas: 4,
        pecas_rascunho: 1,
        pecas_publicadas_com_origem: 3,
        percentagem_adocao: 75,
        meta_adocao_pct: 90,
        cumpre_meta_adocao: false,
      },
      desempenho: {
        total_verificacoes_medidas: 2,
        tempo_medio_verificacao_segundos: 5400,
        tempo_medio_verificacao_minutos: 90,
        meta_verificacao_minutos: 5,
        cumpre_meta_verificacao: false,
        total_analises_ia: 8,
        tempo_medio_analise_ia_ms: 420,
        tempo_medio_submissao_publicacao_horas: 49,
        meta_rastreio_segundos: 60,
      },
      conteudos: {
        total: 12,
        total_submissoes: 12,
        suspeitos: 2,
        bloqueados: 1,
        com_fonte_confidencial: 4,
        em_cofre_sensivel: 1,
        distribuicao_por_estado: [{ estado: 'Publicado', total: 5 }],
      },
    });
    const user = userEvent.setup();

    render(
      <MemoryRouter>
        <DirecaoPage />
      </MemoryRouter>
    );

    expect(await screen.findByText('75%')).toBeInTheDocument();
    expect(screen.getByText('Submissões no período').parentElement).toHaveTextContent('12');
    expect(screen.getByText('90 min')).toBeInTheDocument();
    expect(screen.getByText('420 ms')).toBeInTheDocument();
    expect(screen.getByText('49 h')).toBeInTheDocument();
    expect(screen.getByText(/Menor privilégio ativo/i)).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('Período'), '90');
    await waitFor(() => expect(obterIndicadores).toHaveBeenLastCalledWith(90));
  });
});
