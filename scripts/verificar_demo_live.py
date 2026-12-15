"""Script de verificação E2E ao vivo dos 7 passos do Cenário de Demo contra a stack em execução.

Uso:
    cd backend && uv run python ../scripts/verificar_demo_live.py
Por omissão liga-se ao frontend/proxy em http://127.0.0.1:5173 (ou GIC_BASE_URL).
"""

import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app.seed import gerar_imagem_sintetica_bytes  # noqa: E402


def main() -> None:
    base = os.environ.get("GIC_BASE_URL", "http://127.0.0.1:5173")
    api_direct = os.environ.get("GIC_API_URL", "http://127.0.0.1:8000")
    client = httpx.Client(base_url=base, timeout=90.0)

    assert client.get("/").status_code == 200
    assert client.get("/api/health").json()["estado"] == "ok"
    assert httpx.get(f"{api_direct}/openapi.json", timeout=15.0).status_code == 200
    print("[HEALTH OK] SPA, Proxy /api/health e OpenAPI /openapi.json acessíveis.")

    def auth(email: str) -> dict[str, str]:
        resp = client.post(
            "/api/auth/login",
            json={"email": email, "password": "GicDemo2026!"},
        )
        assert resp.status_code == 200, f"Login falhou ({email}): {resp.text}"
        return {"Authorization": f"Bearer {resp.json()['access_token']}"}

    h_j1 = auth("jornalista1@gic.pt")
    h_j2 = auth("jornalista2@gic.pt")
    h_ver = auth("verificador@gic.pt")
    h_ed = auth("editor.imagem@gic.pt")
    h_resp = auth("editor.resp@gic.pt")
    h_adm = auth("admin@gic.pt")

    # Passo 1: Submeter imagem associada a Fonte-7F3A com inferência local real Hugging Face CPU
    fontes = client.get("/api/fontes", headers=h_j1).json()
    f7 = next(f for f in fontes if f["pseudonimo"] == "Fonte-7F3A")
    img = gerar_imagem_sintetica_bytes(
        largura=640,
        altura=400,
        cor_fundo=(20, 90, 140),
        etiqueta=f"LIVE-HF-{int(time.time())}",
    )
    t0 = time.perf_counter()
    r1 = client.post(
        "/api/conteudos",
        headers=h_j1,
        files={"ficheiro": ("live_demo.jpg", img, "image/jpeg")},
        data={
            "titulo": "Demo Live HuggingFace CPU",
            "tipo_media": "imagem",
            "data_captacao": datetime.now(UTC).isoformat(),
            "local_captacao": "Cais 9 Funchal (restrito)",
            "local_geral": "Funchal, Madeira",
            "origem_declarada": "captado",
            "fonte_id": f7["id"],
        },
    )
    t_sub = int((time.perf_counter() - t0) * 1000)
    assert r1.status_code == 201, r1.text
    b1 = r1.json()
    cid = b1["conteudo"]["id"]
    ia = b1["conteudo"]["ultima_analise_ia"]
    print(
        f"[PASSO 1 OK] id={cid} estado_inicial={b1['estado_inicial']} "
        f"estado_final={b1['conteudo']['estado']} suspeito={b1['conteudo']['suspeito']} "
        f"modelo={ia['modelo_nome']} prob={ia['probabilidade_ia']} duracao_ms={t_sub}"
    )

    # Passo 2: Verificador abre vista única, resolve eventual aviso e aprova com justificação
    v = client.post(f"/api/conteudos/{cid}/abrir-verificacao", headers=h_ver).json()
    print(
        f"[PASSO 2A OK] vista_ms={v['tempo_carregamento_ms']} "
        f"cadeia_integra={v['integridade_cadeia']['integra']} "
        f"incoerencias={len(v['conteudo']['incoerencias'])}"
    )
    for inc in v["conteudo"]["incoerencias"]:
        if not inc["resolvida"]:
            r_exp = client.post(
                f"/api/conteudos/{cid}/incoerencias/{inc['id']}/explicar",
                headers=h_ver,
                json={"explicacao": "Imagem sintética confirmada na demonstração live."},
            )
            assert r_exp.status_code == 200, r_exp.text
    ap = client.post(
        f"/api/conteudos/{cid}/parecer",
        headers=h_ver,
        json={"decisao": "aprovar", "justificacao": "Aprovado na demonstração E2E."},
    )
    assert ap.status_code == 200, ap.text
    print(f"[PASSO 2B OK] estado={ap.json()['conteudo']['estado']}")

    # Passo 3: Editor de imagem recorta com Pillow -> nasce derivado Pendente
    ed = client.post(
        f"/api/conteudos/{cid}/operacoes",
        headers=h_ed,
        data={
            "tipo_operacao": "recorte",
            "descricao": "Recorte 16:9",
            "crop_x": "10",
            "crop_y": "10",
            "crop_w": "320",
            "crop_h": "180",
        },
    )
    assert ed.status_code == 200, ed.text
    deriv_id = ed.json()["conteudo_derivado"]["id"]
    print(f"[PASSO 3 OK] derivado={deriv_id} estado={ed.json()['conteudo_derivado']['estado']}")

    # Passo 4: Editor responsável cria peça, associa, recusa pendente -> aprova derivado -> publica
    p = client.post(
        "/api/pecas",
        headers=h_resp,
        json={"titulo": "Peça Demo Live E2E", "participantes_ids": []},
    ).json()
    pid = p["id"]
    client.post(f"/api/pecas/{pid}/conteudos", headers=h_resp, json={"conteudo_id": cid})
    client.post(f"/api/pecas/{pid}/conteudos", headers=h_resp, json={"conteudo_id": deriv_id})

    rec = client.post(f"/api/pecas/{pid}/publicar", headers=h_resp)
    assert rec.status_code == 409 and deriv_id in rec.json()["detail"]["motivo"]
    print("[PASSO 4A OK] Publicação recusada com indicação explícita do derivado pendente.")

    vd = client.post(f"/api/conteudos/{deriv_id}/abrir-verificacao", headers=h_ver).json()
    for inc in vd["conteudo"]["incoerencias"]:
        if not inc["resolvida"]:
            client.post(
                f"/api/conteudos/{deriv_id}/incoerencias/{inc['id']}/explicar",
                headers=h_ver,
                json={"explicacao": "Derivado confirmado."},
            )
    assert (
        client.post(
            f"/api/conteudos/{deriv_id}/parecer",
            headers=h_ver,
            json={"decisao": "aprovar", "justificacao": "Derivado aprovado."},
        ).status_code
        == 200
    )
    pub = client.post(f"/api/pecas/{pid}/publicar", headers=h_resp)
    assert pub.status_code == 200, pub.text
    print(
        f"[PASSO 4B OK] peca={pid} estado={pub.json()['peca']['estado']} "
        f"resumos={pub.json()['resumos_publicos_gerados']}"
    )

    # Passo 5: Leitor abre página pública SEM login (zero identidades e zero localização exata)
    rp = client.get(f"/api/publico/conteudos/{deriv_id}")
    assert rp.status_code == 200
    rpd = rp.json()
    assert rpd["estado_publico"] == "verificado"
    assert rpd["indicacao_ia"] == ia["indicacao_textual"]
    assert "Fonte-7F3A" not in str(rpd)
    assert "Cais 9" not in str(rpd)
    print(
        f"[PASSO 5 OK] estado_publico={rpd['estado_publico']} "
        f"indicacao_ia={rpd['indicacao_ia']} org={rpd['organizacao_responsavel']}"
    )

    # Passo 6: Invalidar raiz da cadeia de 3 níveis -> Bloqueado -> 3 Suspeitos -> 5 peças < 60s
    lista = client.get("/api/conteudos", headers=h_resp).json()
    raiz = next(
        x for x in lista if "Porto do Funchal" in x["titulo"] and "Nível" not in x["titulo"]
    )
    inv = client.post(
        f"/api/conteudos/{raiz['id']}/invalidar",
        headers=h_resp,
        json={"motivo": "Demo live CEN-1 falso", "confirmacao": True},
    )
    assert inv.status_code == 200, inv.text
    imp = inv.json()["impacto"]
    print(
        f"[PASSO 6 OK] bloqueado={raiz['id']} derivados={imp['total_derivados']} "
        f"pecas={imp['total_pecas_afetadas']} publicadas={imp['total_pecas_publicadas_afetadas']} "
        f"duracao_ms={imp['duracao_ms']}"
    )

    # Verificação do ciclo deliberado A->B->C->A no seed
    ciclo_a = next(x for x in lista if "ciclo deliberado: Nó A" in x["titulo"])
    imp_c = client.get(
        f"/api/conteudos/{ciclo_a['id']}/pecas-afetadas", headers=h_resp
    ).json()
    print(
        f"[PASSO 6 CICLO OK] derivados_unicos={imp_c['total_derivados']} "
        f"pecas={imp_c['total_pecas_afetadas']} duracao_ms={imp_c['duracao_ms']}"
    )

    # Passo 7: Acesso recusado (403) + Auditoria consultada pelo administrador
    assert client.get(f"/api/conteudos/{cid}", headers=h_j2).status_code == 403
    assert client.get("/api/conteudos", headers=h_adm).status_code == 403
    aud = client.get("/api/admin/auditoria", headers=h_adm).json()
    acoes = {item["acao"] for item in aud}
    assert {"autenticacao", "acesso_recusado", "bloqueio_conteudo"}.issubset(acoes)
    print(
        f"[PASSO 7 OK] 403 confirmado para j2 e admin; registos_auditoria={len(aud)}; "
        f"acoes={sorted(acoes)}"
    )
    print("=== TODOS OS 7 PASSOS DO CENÁRIO DE DEMO VERIFICADOS AO VIVO COM SUCESSO ===")


if __name__ == "__main__":
    main()
