"""Script de seed idempotente com dados 100% sintéticos para demonstração e testes (RP-04).

Rastreabilidade: RP-04 (sem imagens reais de pessoas, fontes ou menores), RF-01..RF-31.
Cria:
- 8 utilizadores demo (todos os 7 perfis, incluindo 2 jornalistas para demonstrar RF-31)
- 3 fontes confidenciais com pseudónimos estáveis (Fonte-7F3A, Fonte-4B9C, Fonte-2E11)
- Imagens sintéticas (paisagens geométricas + imagem simulada IA) e um vídeo MP4 sintético curto
- Uma cadeia de derivação com 3 níveis (Original -> Nível 1 Recorte -> Nível 2 Ajuste -> Nível 3 Montagem)
- 5 peças (3 publicadas + 2 rascunho) ligadas à cadeia de 3 níveis para demonstrar RF-25
- Um ciclo deliberado de derivação (Ciclo-A -> Ciclo-B -> Ciclo-C -> Ciclo-A) para testar RF-25
- Um conteúdo Pendente de verificação (e outro Suspeito) prontos para demonstração
"""

import io
import logging
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.domain.ai import DetetorFake, definir_detetor_ia_override
from app.domain.auth import hash_password, registar_auditoria
from app.domain.chain import acrescentar_operacao
from app.domain.config_service import garantir_configuracoes_padrao
from app.domain.state_machine import ContextoTransicao, EventoTransicao, transicionar_estado
from app.models.conteudo import Conteudo, Derivacao
from app.models.enums import (
    NivelRiscoFonte,
    OrigemDeclarada,
    PerfilNome,
    TipoMedia,
    TipoOperacao,
)
from app.models.fonte import Fonte
from app.models.peca import Peca
from app.models.sistema import Auditoria
from app.models.utilizador import Utilizador
from app.schemas.conteudo import ParecerRequest
from app.schemas.peca import PecaCreate
from app.services.edicao_service import registar_operacao_edicao
from app.services.pecas_service import associar_conteudo_peca, criar_peca, publicar_peca
from app.services.submissao_service import submeter_conteudo
from app.services.verificacao_service import (
    abrir_ou_consultar_vista_verificacao,
    explicar_incoerencia,
    registar_parecer,
)

logger = logging.getLogger("gic.seed")

DEMO_PASSWORD = "GicDemo2026!"

UTILIZADORES_SEED: list[tuple[str, str, PerfilNome]] = [
    ("jornalista1@gic.pt", "Ana Silva (Jornalista)", PerfilNome.FORNECEDOR),
    ("jornalista2@gic.pt", "Bruno Costa (Jornalista)", PerfilNome.FORNECEDOR),
    ("editor.imagem@gic.pt", "Carla Mendes (Editora Imagem)", PerfilNome.EDITOR_IMAGEM),
    ("verificador@gic.pt", "Diogo Pereira (Verificador)", PerfilNome.VERIFICADOR),
    ("editor.resp@gic.pt", "Eva Martins (Editora Responsável)", PerfilNome.EDITOR_RESPONSAVEL),
    ("admin@gic.pt", "Filipe Sousa (Administrador TI)", PerfilNome.ADMINISTRADOR),
    ("arquivo@gic.pt", "Gisela Rocha (Arquivo)", PerfilNome.ARQUIVO),
    ("direcao@gic.pt", "Henrique Alves (Direção)", PerfilNome.DIRECAO),
]


def gerar_imagem_sintetica_bytes(
    *,
    largura: int = 640,
    altura: int = 400,
    cor_fundo: tuple[int, int, int] = (30, 64, 110),
    cor_destaque: tuple[int, int, int] = (240, 180, 60),
    etiqueta: str = "GIC",
    formato: str = "JPEG",
) -> bytes:
    """Gera imagem sintética geométrica (zero pessoas reais — RP-04)."""
    img = Image.new("RGB", (largura, altura), cor_fundo)
    draw = ImageDraw.Draw(img)
    # Padrão geométrico simples (horizonte, montanhas e sol sintéticos)
    draw.rectangle([0, int(altura * 0.65), largura, altura], fill=(40, 95, 75))
    draw.polygon(
        [(0, int(altura * 0.65)), (int(largura * 0.35), int(altura * 0.25)), (int(largura * 0.7), int(altura * 0.65))],
        fill=(65, 90, 120),
    )
    draw.ellipse([largura - 140, 40, largura - 60, 120], fill=cor_destaque)
    draw.rectangle([24, 24, 340, 68], fill=(15, 23, 42))
    draw.text((36, 40), f"DADO SINTETICO RP-04 | {etiqueta}", fill=(248, 250, 252))

    buf = io.BytesIO()
    img.save(buf, format=formato)
    return buf.getvalue()


def gerar_video_sintetico_mp4_bytes(frames: int = 12, fps: int = 6) -> bytes:
    """Gera vídeo MP4 sintético curto (2 s, padrões geométricos — RP-04)."""
    largura, altura = 320, 240
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
        caminho_tmp = Path(tmp.name)
    try:
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")  # type: ignore[attr-defined]
        writer = cv2.VideoWriter(str(caminho_tmp), fourcc, float(fps), (largura, altura))
        for i in range(frames):
            frame = np.zeros((altura, largura, 3), dtype=np.uint8)
            frame[:, :] = (40 + i * 10, 75, 130 - i * 4)
            cx = 40 + i * 20
            cv2.circle(frame, (cx, 120), 28, (60, 200, 245), -1)
            cv2.putText(
                frame,
                f"GIC VIDEO SINTETICO #{i + 1}",
                (18, 36),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                1,
            )
            writer.write(frame)
        writer.release()
        return caminho_tmp.read_bytes()
    finally:
        caminho_tmp.unlink(missing_ok=True)


def _garantir_utilizadores(db: Session) -> dict[str, Utilizador]:
    pw_hash = hash_password(DEMO_PASSWORD)
    mapa: dict[str, Utilizador] = {}
    for email, nome, perfil in UTILIZADORES_SEED:
        u = db.execute(select(Utilizador).where(Utilizador.email == email)).scalar_one_or_none()
        if u is None:
            u = Utilizador(
                email=email,
                nome=nome,
                password_hash=pw_hash,
                perfil=perfil,
                ativo=True,
            )
            db.add(u)
            db.flush()
        mapa[email] = u
    db.commit()
    return mapa


def _garantir_fontes(db: Session) -> dict[str, Fonte]:
    definicoes = [
        ("Fonte-7F3A", NivelRiscoFonte.ALTO),
        ("Fonte-4B9C", NivelRiscoFonte.MEDIO),
        ("Fonte-2E11", NivelRiscoFonte.BAIXO),
    ]
    mapa: dict[str, Fonte] = {}
    for pseudo, risco in definicoes:
        f = db.execute(select(Fonte).where(Fonte.pseudonimo == pseudo)).scalar_one_or_none()
        if f is None:
            f = Fonte(pseudonimo=pseudo, nivel_risco=risco)
            db.add(f)
            db.flush()
        mapa[pseudo] = f
    db.commit()
    return mapa


def executar_seed(db: Session | None = None) -> None:
    """Popula a base de dados de forma idempotente com dados completos de demonstração."""
    gerir_sessao = db is None
    sess = db or SessionLocal()
    try:
        garantir_configuracoes_padrao(sess)
        sess.commit()

        users = _garantir_utilizadores(sess)
        fontes = _garantir_fontes(sess)

        # Idempotência: se as peças de seed já existem, não duplica cenários
        ja_tem_seed = sess.execute(
            select(Peca).where(Peca.titulo == "Peça 1: Reportagem Porto do Funchal (Original)")
        ).scalar_one_or_none()
        if ja_tem_seed is not None:
            logger.info("[GIC Seed] Dados de demonstração já existem; seed idempotente concluído.")
            return

        j1 = users["jornalista1@gic.pt"]
        j2 = users["jornalista2@gic.pt"]
        ed_img = users["editor.imagem@gic.pt"]
        verif = users["verificador@gic.pt"]
        ed_resp = users["editor.resp@gic.pt"]
        adm = users["admin@gic.pt"]

        # Usa detetor determinístico durante o seed para arranque rápido e reprodutível
        definir_detetor_ia_override(DetetorFake())
        try:
            agora = datetime.now(UTC)

            # 1) Conteúdo raiz de demonstração (cadeia de 3 níveis -> 5 peças para RF-25)
            img_raiz = gerar_imagem_sintetica_bytes(
                cor_fundo=(25, 70, 125), cor_destaque=(250, 200, 70), etiqueta="RAIZ-PORTO"
            )
            res_raiz = submeter_conteudo(
                sess,
                utilizador=j1,
                nome_ficheiro="foto_real_porto_funchal.jpg",
                dados_ficheiro=img_raiz,
                titulo="Fotografia aérea sintética: Porto do Funchal",
                tipo_media=TipoMedia.IMAGEM,
                data_captacao=agora - timedelta(hours=6),
                local_captacao="32.6425 N, 16.9122 W, Cais 8 (acesso restrito)",
                local_geral="Funchal, Região Autónoma da Madeira",
                origem_declarada=OrigemDeclarada.CAPTADO,
                fonte_id=fontes["Fonte-7F3A"].id,
            )
            c_raiz = sess.get(Conteudo, res_raiz.conteudo.id)
            assert c_raiz is not None
            registar_parecer(
                sess, conteudo=c_raiz, verificador=verif, payload=ParecerRequest(decisao="aprovar")
            )

            # Nível 1: Recorte sobre a raiz (RF-14)
            ed_n1 = registar_operacao_edicao(
                sess,
                conteudo=c_raiz,
                utilizador=ed_img,
                tipo_operacao=TipoOperacao.RECORTE,
                descricao="Recorte editorial 16:9 para destaque de capa",
                titulo_derivado="Recorte 16:9 do Porto do Funchal (Nível 1)",
                crop_x=40,
                crop_y=30,
                crop_w=520,
                crop_h=300,
            )
            assert ed_n1.conteudo_derivado is not None
            c_n1 = sess.get(Conteudo, ed_n1.conteudo_derivado.id)
            assert c_n1 is not None
            registar_parecer(
                sess, conteudo=c_n1, verificador=verif, payload=ParecerRequest(decisao="aprovar")
            )

            # Nível 2: Ajuste visual sobre Nível 1
            ed_n2 = registar_operacao_edicao(
                sess,
                conteudo=c_n1,
                utilizador=ed_img,
                tipo_operacao=TipoOperacao.AJUSTE,
                descricao="Ajuste de brilho para versão impressa e mobile",
                titulo_derivado="Ajuste de brilho do Porto do Funchal (Nível 2)",
                ajuste_brilho=1.2,
            )
            assert ed_n2.conteudo_derivado is not None
            c_n2 = sess.get(Conteudo, ed_n2.conteudo_derivado.id)
            assert c_n2 is not None
            registar_parecer(
                sess, conteudo=c_n2, verificador=verif, payload=ParecerRequest(decisao="aprovar")
            )

            # Nível 3: Conversão para PNG sobre Nível 2
            ed_n3 = registar_operacao_edicao(
                sess,
                conteudo=c_n2,
                utilizador=ed_img,
                tipo_operacao=TipoOperacao.CONVERSAO,
                descricao="Conversão para PNG para infografia de redes sociais",
                titulo_derivado="Infografia PNG do Porto do Funchal (Nível 3)",
                formato_destino="png",
            )
            assert ed_n3.conteudo_derivado is not None
            c_n3 = sess.get(Conteudo, ed_n3.conteudo_derivado.id)
            assert c_n3 is not None
            registar_parecer(
                sess, conteudo=c_n3, verificador=verif, payload=ParecerRequest(decisao="aprovar")
            )

            # 5 Peças ligadas à cadeia de 3 níveis (3 publicadas + 2 rascunho) para RF-25
            definicoes_pecas = [
                ("Peça 1: Reportagem Porto do Funchal (Original)", c_raiz.id, [j1.id], True),
                ("Peça 2: Destaque de Capa (Recorte Nível 1)", c_n1.id, [j1.id], True),
                ("Peça 3: Galeria Especial (Ajuste Nível 2)", c_n2.id, [j1.id], True),
                ("Peça 4: Infografia Redes Sociais (Nível 3)", c_n3.id, [j1.id], False),
                ("Peça 5: Dossier Semanal Combinado (Níveis 1 e 3)", c_n3.id, [j1.id], False),
            ]
            for idx, (titulo_p, cid_p, parts, deve_publicar) in enumerate(definicoes_pecas):
                peca_out = criar_peca(
                    sess,
                    responsavel=ed_resp,
                    payload=PecaCreate(
                        titulo=titulo_p,
                        descricao="Peça editorial sintética de demonstração do GIC (RP-04).",
                        participantes_ids=parts,
                    ),
                )
                peca_obj = sess.get(Peca, peca_out.id)
                assert peca_obj is not None
                associar_conteudo_peca(sess, peca=peca_obj, conteudo_id=cid_p)
                if idx == 4:
                    associar_conteudo_peca(sess, peca=peca_obj, conteudo_id=c_n1.id)
                if deve_publicar:
                    publicar_peca(sess, peca=peca_obj, editor_responsavel=ed_resp)

            # 2) Conteúdo privado de jornalista2 (para demonstrar RF-31: j1 não vê conteúdo alheio)
            img_j2 = gerar_imagem_sintetica_bytes(
                cor_fundo=(90, 45, 95), cor_destaque=(255, 220, 120), etiqueta="EXCLUSIVO-J2"
            )
            submeter_conteudo(
                sess,
                utilizador=j2,
                nome_ficheiro="foto_real_investigacao_j2.jpg",
                dados_ficheiro=img_j2,
                titulo="Investigação exclusiva: Repórter Bruno (Privado)",
                tipo_media=TipoMedia.IMAGEM,
                data_captacao=agora - timedelta(hours=3),
                local_captacao="Coordenadas privadas exclusivas da equipa B",
                local_geral="Câmara de Lobos",
                origem_declarada=OrigemDeclarada.CAPTADO,
                fonte_id=fontes["Fonte-4B9C"].id,
            )

            # 3) Conteúdo Suspeito (gerado por IA sintético) Pendente de verificação (para demo RF-10/RF-18)
            img_ia = gerar_imagem_sintetica_bytes(
                cor_fundo=(120, 35, 65), cor_destaque=(120, 240, 220), etiqueta="SINTETICO-IA"
            )
            submeter_conteudo(
                sess,
                utilizador=j1,
                nome_ficheiro="imagem_gerado_ia_teste.png",
                dados_ficheiro=img_ia,
                titulo="Ilustração enviada como fotografia (Suspeita de IA)",
                tipo_media=TipoMedia.IMAGEM,
                data_captacao=agora - timedelta(hours=2),
                local_captacao="Rua da Sé, n.º 12, Funchal (coordenadas exatas)",
                local_geral="Funchal",
                origem_declarada=OrigemDeclarada.CAPTADO,
                fonte_id=fontes["Fonte-7F3A"].id,
            )

            # 4) Vídeo MP4 sintético curto (RF-01 + RF-10 vídeo)
            video_bytes = gerar_video_sintetico_mp4_bytes()
            submeter_conteudo(
                sess,
                utilizador=j1,
                nome_ficheiro="video_real_reportagem_curto.mp4",
                dados_ficheiro=video_bytes,
                titulo="Vídeo sintético de demonstração: Reportagem de terreno",
                tipo_media=TipoMedia.VIDEO,
                data_captacao=agora - timedelta(hours=4),
                local_captacao="Avenida do Mar, Funchal (GPS exato)",
                local_geral="Madeira",
                origem_declarada=OrigemDeclarada.CAPTADO,
                fonte_id=fontes["Fonte-2E11"].id,
            )

            # 5) Cenário com ciclo deliberado (Ciclo-A -> Ciclo-B -> Ciclo-C -> Ciclo-A) para RF-25
            ciclo_ids = []
            for letra, cor in [("A", (20, 90, 90)), ("B", (35, 110, 80)), ("C", (50, 125, 70))]:
                img_c = gerar_imagem_sintetica_bytes(
                    cor_fundo=cor, etiqueta=f"CICLO-{letra}"
                )
                res_c = submeter_conteudo(
                    sess,
                    utilizador=j1,
                    nome_ficheiro=f"foto_real_ciclo_{letra.lower()}.jpg",
                    dados_ficheiro=img_c,
                    titulo=f"Cenário de ciclo deliberado: Nó {letra}",
                    tipo_media=TipoMedia.IMAGEM,
                    data_captacao=agora - timedelta(hours=5),
                    local_captacao=f"Estúdio de teste sintético {letra}",
                    local_geral="Funchal",
                    origem_declarada=OrigemDeclarada.CAPTADO,
                )
                c_obj = sess.get(Conteudo, res_c.conteudo.id)
                assert c_obj is not None
                registar_parecer(
                    sess, conteudo=c_obj, verificador=verif, payload=ParecerRequest(decisao="aprovar")
                )
                ciclo_ids.append(c_obj.id)

            sess.add_all(
                [
                    Derivacao(origem_id=ciclo_ids[0], derivado_id=ciclo_ids[1]),
                    Derivacao(origem_id=ciclo_ids[1], derivado_id=ciclo_ids[2]),
                    Derivacao(origem_id=ciclo_ids[2], derivado_id=ciclo_ids[0]),
                ]
            )
            sess.commit()

            peca_ciclo_out = criar_peca(
                sess,
                responsavel=ed_resp,
                payload=PecaCreate(
                    titulo="Peça teste de ciclo: Montagem circular",
                    descricao="Peça associada ao ciclo deliberado A->B->C->A para validar RF-25.",
                    participantes_ids=[j1.id],
                ),
            )
            peca_ciclo = sess.get(Peca, peca_ciclo_out.id)
            assert peca_ciclo is not None
            associar_conteudo_peca(sess, peca=peca_ciclo, conteudo_id=ciclo_ids[2])
            publicar_peca(sess, peca=peca_ciclo, editor_responsavel=ed_resp)

            # 6) Conteúdo devolvido ao fornecedor (RF-21 + notificação inicial para Ana Silva)
            img_dev = gerar_imagem_sintetica_bytes(
                cor_fundo=(70, 95, 130), cor_destaque=(255, 195, 90), etiqueta="DEVOLVIDO-RF21"
            )
            res_dev = submeter_conteudo(
                sess,
                utilizador=j1,
                nome_ficheiro="foto_real_cais_esclarecimento.jpg",
                dados_ficheiro=img_dev,
                titulo="Registo portuário sintético (Esclarecimento pedido)",
                tipo_media=TipoMedia.IMAGEM,
                data_captacao=agora - timedelta(hours=8),
                local_captacao="Cais Norte, armazém 3 (acesso interno)",
                local_geral="Funchal, Madeira",
                origem_declarada=OrigemDeclarada.CAPTADO,
                fonte_id=fontes["Fonte-4B9C"].id,
            )
            c_dev = sess.get(Conteudo, res_dev.conteudo.id)
            assert c_dev is not None
            registar_parecer(
                sess,
                conteudo=c_dev,
                verificador=verif,
                payload=ParecerRequest(
                    decisao="devolver",
                    motivo="Confirmar se o enquadramento original sofreu recorte antes da submissão.",
                ),
            )

            # 7) Conteúdo rejeitado na verificação (para filtro Rejeitado e histórico editorial)
            img_rej = gerar_imagem_sintetica_bytes(
                cor_fundo=(135, 50, 55), cor_destaque=(240, 120, 120), etiqueta="REJEITADO-SEM-FONTE"
            )
            res_rej = submeter_conteudo(
                sess,
                utilizador=j1,
                nome_ficheiro="montagem_nao_verificavel.png",
                dados_ficheiro=img_rej,
                titulo="Montagem sintética sem contexto verificável (Rejeitado)",
                tipo_media=TipoMedia.IMAGEM,
                data_captacao=agora - timedelta(hours=10),
                local_captacao="Origem externa não confirmada",
                local_geral="Região Autónoma da Madeira",
                origem_declarada=OrigemDeclarada.NAO_DECLARADA,
            )
            c_rej = sess.get(Conteudo, res_rej.conteudo.id)
            assert c_rej is not None
            registar_parecer(
                sess,
                conteudo=c_rej,
                verificador=verif,
                payload=ParecerRequest(
                    decisao="rejeitar",
                    motivo="Não foi possível confirmar a proveniência nem a autoria do material.",
                ),
            )

            # 8) Conteúdo histórico publicado e arquivado (para o perfil Arquivo ver Arquivado e Publicado)
            img_arq = gerar_imagem_sintetica_bytes(
                cor_fundo=(45, 85, 70), cor_destaque=(220, 220, 180), etiqueta="ARQUIVO-HISTORICO"
            )
            res_arq = submeter_conteudo(
                sess,
                utilizador=j1,
                nome_ficheiro="foto_real_mercado_arquivo.jpg",
                dados_ficheiro=img_arq,
                titulo="Reportagem sintética de arquivo: Mercado dos Lavradores (Arquivado)",
                tipo_media=TipoMedia.IMAGEM,
                data_captacao=agora - timedelta(days=5),
                local_captacao="Zona histórica do Funchal (registo de arquivo)",
                local_geral="Funchal, Região Autónoma da Madeira",
                origem_declarada=OrigemDeclarada.CAPTADO,
                fonte_id=fontes["Fonte-2E11"].id,
            )
            c_arq = sess.get(Conteudo, res_arq.conteudo.id)
            assert c_arq is not None
            vista_arq = abrir_ou_consultar_vista_verificacao(
                sess, conteudo=c_arq, verificador=verif, registar_abertura=True
            )
            for inc in vista_arq.conteudo.incoerencias:
                if not inc.resolvida:
                    explicar_incoerencia(
                        sess,
                        conteudo=c_arq,
                        incoerencia_id=inc.id,
                        verificador=verif,
                        explicacao="Material captado há 5 dias e submetido após consolidação do dossiê de arquivo.",
                    )
            registar_parecer(
                sess,
                conteudo=c_arq,
                verificador=verif,
                payload=ParecerRequest(decisao="aprovar"),
            )
            peca_arq_out = criar_peca(
                sess,
                responsavel=ed_resp,
                payload=PecaCreate(
                    titulo="Peça de Arquivo: Crónica Urbana do Funchal",
                    descricao="Peça concluída e arquivada de demonstração.",
                    participantes_ids=[j1.id],
                ),
            )
            peca_arq = sess.get(Peca, peca_arq_out.id)
            assert peca_arq is not None
            associar_conteudo_peca(sess, peca=peca_arq, conteudo_id=c_arq.id)
            publicar_peca(sess, peca=peca_arq, editor_responsavel=ed_resp)
            transicionar_estado(
                c_arq,
                EventoTransicao.ARQUIVAR,
                ContextoTransicao(peca_concluida=True),
            )
            acrescentar_operacao(
                sess,
                conteudo_id=c_arq.id,
                tipo=TipoOperacao.ARQUIVAMENTO,
                autor_id=ed_resp.id,
                detalhes={"peca_id": str(peca_arq.id), "motivo": "Peça concluída e arquivada"},
                hash_antes=c_arq.hash_sha256,
                hash_depois=c_arq.hash_sha256,
            )
            sess.commit()

            # 9) Registos iniciais na trilha de auditoria (RF-33) caso esteja vazia
            ja_tem_auditoria = sess.execute(select(Auditoria.id).limit(1)).first()
            if ja_tem_auditoria is None:
                registar_auditoria(
                    sess,
                    acao="criar_utilizador",
                    resultado="sucesso",
                    utilizador=adm,
                    recurso="/api/admin/utilizadores",
                    detalhes={"evento": "inicializacao_contas_demonstracao", "total": len(users)},
                    ip_origem="127.0.0.1",
                )
                registar_auditoria(
                    sess,
                    acao="autenticacao",
                    resultado="sucesso",
                    utilizador=j1,
                    recurso="/api/auth/login",
                    detalhes={"origem": "seed_demonstracao"},
                    ip_origem="127.0.0.1",
                )
                registar_auditoria(
                    sess,
                    acao="acesso_recusado",
                    resultado="recusado",
                    utilizador=adm,
                    recurso="/api/conteudos",
                    detalhes={"motivo": "Registo ilustrativo de menor privilégio (RF-31)"},
                    ip_origem="127.0.0.1",
                )
                sess.commit()

            logger.info("[GIC Seed] Seed completo de demonstração criado com sucesso.")
        finally:
            definir_detetor_ia_override(None)
    finally:
        if gerir_sessao:
            sess.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    executar_seed()
