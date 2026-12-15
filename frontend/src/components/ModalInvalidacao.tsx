import React, { useState } from 'react';
import { ShieldAlert } from 'lucide-react';

interface ModalInvalidacaoProps {
  aberto: boolean;
  tituloConteudo: string;
  carregando: boolean;
  onCancelar: () => void;
  onConfirmar: (motivo: string) => void;
}

/**
 * Diálogo modal de confirmação explícita e motivo obrigatório para bloqueio (RF-24, RI-05).
 */
export const ModalInvalidacao: React.FC<ModalInvalidacaoProps> = ({
  aberto,
  tituloConteudo,
  carregando,
  onCancelar,
  onConfirmar,
}) => {
  const [motivo, setMotivo] = useState('');
  const [confirmado, setConfirmado] = useState(false);

  if (!aberto) return null;

  const podeSubmeter = motivo.trim().length >= 5 && confirmado && !carregando;

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="modal-invalidar-titulo"
    >
      <div className="modal-box">
        <h2 id="modal-invalidar-titulo" className="card-title" style={{ color: '#9f1239' }}>
          <ShieldAlert size={20} aria-hidden="true" />
          Confirmar bloqueio de conteúdo
        </h2>
        <p className="muted" style={{ marginTop: 0, color: '#334155' }}>
          O conteúdo <strong>{tituloConteudo}</strong> ficará bloqueado de imediato. Ninguém poderá
          descarregá-lo nem reutilizá-lo, e todos os derivados serão sinalizados como suspeitos.
        </p>

        <div className="form-group">
          <label htmlFor="motivo-invalidacao" className="form-label">
            Motivo da invalidação
          </label>
          <textarea
            id="motivo-invalidacao"
            className="textarea"
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
            placeholder="Descreva o motivo do bloqueio (mínimo 5 caracteres)."
          />
        </div>

        <div className="form-group">
          <label className="row-wrap" style={{ cursor: 'pointer', fontSize: '0.88rem', fontWeight: 600 }}>
            <input
              type="checkbox"
              checked={confirmado}
              onChange={(e) => setConfirmado(e.target.checked)}
            />
            <span>Confirmo que pretendo invalidar e bloquear este conteúdo.</span>
          </label>
        </div>

        <div className="row-wrap" style={{ justifyContent: 'flex-end' }}>
          <button type="button" className="btn btn-secondary" onClick={onCancelar}>
            Cancelar
          </button>
          <button
            type="button"
            className="btn btn-danger"
            disabled={!podeSubmeter}
            onClick={() => onConfirmar(motivo.trim())}
          >
            {carregando ? 'A bloquear...' : 'Confirmar bloqueio imediato'}
          </button>
        </div>
      </div>
    </div>
  );
};
