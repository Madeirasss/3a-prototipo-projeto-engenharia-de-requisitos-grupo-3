"""Testes de aceitação para RF-10 (Análise de IA e marca Suspeito), RF-12, RF-13, RI-07, RNF-16.

Critério RF-10: num conjunto de teste com imagens reais e geradas por IA (livres de direitos
ou sintéticas), o sistema regista a probabilidade e marca Suspeito acima do limiar configurável.
"""

from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from app.domain.ai import DetetorFake, DetetorHuggingFace, DetetorIA, definir_detetor_ia_override
from app.models.enums import EstadoConteudo
from app.models.utilizador import Utilizador
from app.seed import gerar_imagem_sintetica_bytes, gerar_video_sintetico_mp4_bytes
from tests.conftest import autenticar_header


def test_rf10_imagens_reais_e_ia_marca_suspeito_sem_bloquear(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-10 / RF-13 / RN-8 / RD-04: regista probabilidade, modelo, versão, data e marca Suspeito sem bloquear."""
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    agora = datetime.now(UTC).isoformat()

    # Imagem normal ("real") -> probabilidade <= 0.5 -> suspeito False
    img_real = gerar_imagem_sintetica_bytes(etiqueta="REAL-1")
    r_real = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("foto_real_campo.jpg", img_real, "image/jpeg")},
        data={
            "titulo": "Fotografia real de teste",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
            "origem_declarada": "captado",
        },
    )
    assert r_real.status_code == 201
    c_real = r_real.json()["conteudo"]
    assert c_real["suspeito"] is False
    assert c_real["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value
    ia_real = c_real["ultima_analise_ia"]
    assert ia_real is not None
    assert 0.0 <= ia_real["probabilidade_ia"] <= 0.5
    assert ia_real["modelo_nome"]
    assert ia_real["modelo_versao"]
    assert ia_real["analisado_em"]
    assert "conteudo_sensivel" in ia_real

    # Imagem gerada por IA -> probabilidade > 0.5 -> suspeito True, NUNCA bloqueado (RF-13/RN-8)
    img_ai = gerar_imagem_sintetica_bytes(etiqueta="AI-GEN-1", cor_fundo=(130, 30, 60))
    r_ai = client.post(
        "/api/conteudos",
        headers=headers,
        files={"ficheiro": ("imagem_gerado_ia_sintetica.png", img_ai, "image/png")},
        data={
            "titulo": "Imagem sintética gerada por IA",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
            "origem_declarada": "captado",
        },
    )
    assert r_ai.status_code == 201
    c_ai = r_ai.json()["conteudo"]
    assert c_ai["suspeito"] is True
    assert c_ai["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value  # Nunca Bloqueado pela IA!
    assert c_ai["ultima_analise_ia"]["probabilidade_ia"] > 0.5


def test_rf10_limiar_configuravel_pelo_administrador_rnf16(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-10 / RNF-16: administrador altera limiar de IA sem alterar código e marcação reflete novo limiar."""
    h_admin = autenticar_header(client, utilizadores_demo["administrador"].email)
    h_forn = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    agora = datetime.now(UTC).isoformat()

    # Sobe o limiar para 0.80 -> probabilidade 0.72 NÃO marca Suspeito
    upd = client.put(
        "/api/admin/configuracoes/limiar_probabilidade_ia",
        headers=h_admin,
        json={"valor": "0.80"},
    )
    assert upd.status_code == 200
    assert upd.json()["valor"] == "0.80"

    img1 = gerar_imagem_sintetica_bytes(etiqueta="LIMIAR-ALTO")
    r1 = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={"ficheiro": ("foto_alterado_ia_1.jpg", img1, "image/jpeg")},
        data={
            "titulo": "Teste limiar 0.80",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
        },
    )
    assert r1.status_code == 201
    assert r1.json()["conteudo"]["ultima_analise_ia"]["probabilidade_ia"] == 0.72
    assert r1.json()["conteudo"]["suspeito"] is False

    # Baixa o limiar para 0.60 -> probabilidade 0.72 MARCA Suspeito
    upd2 = client.put(
        "/api/admin/configuracoes/limiar_probabilidade_ia",
        headers=h_admin,
        json={"valor": "0.60"},
    )
    assert upd2.status_code == 200

    img2 = gerar_imagem_sintetica_bytes(etiqueta="LIMIAR-BAIXO", cor_fundo=(80, 90, 20))
    r2 = client.post(
        "/api/conteudos",
        headers=h_forn,
        files={"ficheiro": ("foto_alterado_ia_2.jpg", img2, "image/jpeg")},
        data={
            "titulo": "Teste limiar 0.60",
            "tipo_media": "imagem",
            "data_captacao": agora,
            "local_captacao": "Funchal",
        },
    )
    assert r2.status_code == 201
    assert r2.json()["conteudo"]["suspeito"] is True


def test_rf10_analise_video_agrega_frames_e_repeticao_rf12(
    client: TestClient,
    utilizadores_demo: dict[str, Utilizador],
) -> None:
    """RF-10 / RF-12: vídeo extrai frames e agrega; falha transitória é repetida automaticamente."""
    headers = autenticar_header(client, utilizadores_demo["fornecedor1"].email)
    vid = gerar_video_sintetico_mp4_bytes(frames=6, fps=6)

    detetor = DetetorFake(falhar_primeira_vez=True)
    definir_detetor_ia_override(detetor)
    try:
        resp = client.post(
            "/api/conteudos",
            headers=headers,
            files={"ficheiro": ("video_gerado_ia_teste.mp4", vid, "video/mp4")},
            data={
                "titulo": "Vídeo suspeito IA",
                "tipo_media": "video",
                "data_captacao": datetime.now(UTC).isoformat(),
                "local_captacao": "Funchal",
            },
        )
    finally:
        definir_detetor_ia_override(None)

    assert resp.status_code == 201
    assert detetor.chamadas == 2  # 1.ª falhou, repetição automática teve sucesso (RF-12)
    conteudo = resp.json()["conteudo"]
    assert conteudo["estado"] == EstadoConteudo.PENDENTE_VERIFICACAO.value
    assert conteudo["suspeito"] is True
    assert conteudo["ultima_analise_ia"]["detalhes"]["frames_analisados"] >= 1


def test_rf10_ri07_contrato_detetor_huggingface(tmp_path: Path) -> None:
    """RI-07 / RP-06: valida interface abstrata e instância local DetetorHuggingFace."""
    detetor = DetetorHuggingFace(model_name="Ateeqq/ai-vs-human-image-detector")
    assert isinstance(detetor, DetetorIA)
    assert detetor.model_name == "Ateeqq/ai-vs-human-image-detector"
    _ = tmp_path
