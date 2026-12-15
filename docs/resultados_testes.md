# Plano e Relatório de Testes de Aceitação e Validação (Protótipo GIC, 3.ª Entrega)

**Sistema:** GIC, Sistema de Gestão e Integridade de Conteúdos Digitais (Grupo 3, LEI, Universidade da Madeira)  
**Última execução registada:** 11 de dezembro de 2026

---

## 1. Introdução

Este documento reúne o plano de aceitação e os resultados reais de verificação e validação do protótipo funcional do **GIC**, construído para a 3.ª entrega de Engenharia de Requisitos. O protótipo implementa o ciclo editorial completo de proveniência digital: autenticação e menor privilégio, submissão atómica de imagens e vídeos com proteção de fontes confidenciais por pseudónimo, análise local por IA em CPU, vista única de verificação com cadeia assinada Ed25519 e deteção de incoerências, edição com criação de conteúdos derivados, publicação condicionada em peças, resumo público para leitores sem conta e invalidação com identificação recursiva de peças afetadas em menos de 60 segundos.

---

## 2. Objetivos (Verificação e Validação)

A estratégia de testes separa de forma explícita duas dimensões complementares:

1. **Verificação (conformidade com a especificação):** Comprovar, através de testes automatizados repetíveis, análise estática e medições de desempenho, que o sistema cumpre exatamente as regras de negócio, transições de estado, contratos de API, restrições de segurança/privacidade e limites de tempo definidos na 2.ª entrega e detalhados em `docs/criterios_aceitacao.md`.
2. **Validação (adequação às necessidades de negócio e dos utilizadores):** Confirmar, através da demonstração ponta a ponta do cenário editorial completo (7 passos), do portal público sem conta e do protocolo de teste de usabilidade (`docs/teste_usabilidade.md`), que a solução resolve de facto os problemas reais da redação, dos verificadores sob pressão e dos leitores.

---

## 3. Âmbito dos Testes

### 3.1 Incluído neste ciclo de testes
- Os **10 requisitos funcionais prioritários** (`RF-31`, `RF-01`, `RF-09`, `RF-10`, `RF-18`, `RF-14`, `RF-23`, `RF-29`, `RF-24`, `RF-25`).
- Os requisitos funcionais complementares implementados para fechar a robustez do fluxo (`RF-02`, `RF-03`, `RF-04`, `RF-07`, `RF-08`, `RF-12`, `RF-13`, `RF-15`, `RF-16`, `RF-19`, `RF-20`, `RF-21`, `RF-22`, `RF-26`, `RF-30`, `RF-32`, `RF-33`).
- Os **9 requisitos não funcionais Must** (`RNF-01`, `RNF-02`, `RNF-05`, `RNF-06`, `RNF-08`, `RNF-09`, `RNF-10`, `RNF-13`, `RNF-15`) e os requisitos Should/interface/dados/legais aplicáveis (`RNF-03`, `RNF-07`, `RNF-11`, `RNF-14`, `RNF-16`, `RNF-17`, `RNF-18`, `RI-01` a `RI-08`, `RD-01` a `RD-09`, `RL-01`, `RL-03`, `RL-04`, `RL-05`, `RP-01` a `RP-06`).
- Máquina de estados completa (12 estados e 18 transições) e fluxo E2E dos 7 passos do cenário de demonstração.

### 3.2 Explicitamente fora de âmbito (controlo de escopo)
- `RF-06` (captação offline sem ligação), `RF-36` (exportação normalizada C2PA) e comentários de leitores (`QA-2`).
- Desfoque automático de rostos de menores por visão computacional (`RF-11` apenas coberto na componente de cofre cifrado `/storage/cofre` e flag `conteudo_sensivel`).
- Testes de carga de produção contínua (`RNF-04` 500 submissões/dia e `RNF-12` disponibilidade mensal 99 %).

---

## 4. Ambiente de Testes

- **Sistema operativo e runtimes:** Windows 11 x64, Python 3.12.12 (`uv`), PostgreSQL 18.3 real (bases dedicadas `gic_db` e `gic_test_db`), Node.js 24.14.1, Vite e React 18 com TypeScript estrito.
- **Modelo de IA local:** PyTorch 2.15.0+cpu, Transformers 4.57.6, `Ateeqq/ai-vs-human-image-detector` (licença Apache-2.0) em inferência 100 % local em CPU, mais `DetetorFake` determinístico nas suites rápidas de regressão.
- **Dados de teste (`RP-04`):** 100 % sintéticos (imagens geradas programaticamente com Pillow e vídeo MP4 sintético curto), sem qualquer imagem real de pessoas, menores ou fontes confidenciais.
- **Nota sobre Docker Compose (`RNF-18` / `RP-02`):** Os ficheiros `docker-compose.yml`, `docker-compose.tls.yml`, `backend/Dockerfile`, `frontend/Dockerfile` e `infra/nginx/*.conf` estão completos e revistos. Como o posto de desenvolvimento onde os testes foram corridos não tem Docker Desktop/WSL instalado, a execução real decorreu nativamente sobre exatamente a mesma stack, ficando a verificação em contentores assinalada como pendente de máquina com Docker Engine.

---

## 5. Resultados dos Testes Automatizados e Medições

### 5.1 Resumo Global das Execuções

| Camada / Verificação | Comando / Ferramenta | Resultado na Última Execução | Total / Métrica |
|---|---|---|---|
| **Backend: Linting** | `.venv/Scripts/python.exe -m ruff check app tests` | **PASSOU** (0 erros) | 64 ficheiros (`49 app` + `15 tests`) |
| **Backend: Tipagem estrita** | `.venv/Scripts/python.exe -m mypy app` | **PASSOU** (0 erros) | 49 ficheiros |
| **Backend: Migrações e Seed** | `.venv/Scripts/python.exe -m alembic upgrade head` e auto-seed (`AUTO_SEED=true` + `app.seed`) | **PASSOU** | 15 tabelas criadas · seed idempotente (arranque automático confirmado) |
| **Backend: Testes automatizados** | `.venv/Scripts/python.exe -m pytest` (PostgreSQL real `gic_test_db`, porta 5433) | **PASSOU** (41/41 em 29,92 s) | **41 / 41 verdes** |
| **IA Local CPU: Inferência real** | `DetetorHuggingFace` (`Ateeqq/ai-vs-human-image-detector`) e FFmpeg | **PASSOU** | Submissão ao vivo com IA (carga inicial CPU): **2 519 ms** · Ref. isolada (27/11): imagem **422 ms**, vídeo MP4 **2 658 ms** |
| **Frontend: Linting** | `npm run lint` (`eslint src --max-warnings=0`) | **PASSOU** (0 erros, 0 avisos) | 100 % limpo |
| **Frontend: Tipagem e Build** | `npm run build` (`tsc --noEmit && vite build`) | **PASSOU** (4,46 s) | JS **262,99 kB** (76,16 kB gzip) · CSS **18,14 kB** (4,60 kB gzip) |
| **Frontend: Testes de interface** | `npm run test` (`vitest run`) | **PASSOU** (12,19 s) | **7 / 7 verdes** |
| **Demo E2E ao vivo (7 passos)** | `scripts/verificar_demo_live.py` via proxy Vite (`5173`), FastAPI (`8000`), PostgreSQL (`5433`) e HF CPU | **PASSOU** | **7 / 7 passos e ciclo `A -> B -> C -> A`** |

> **Notas de auditoria e revalidação (29 de novembro e 11 de dezembro de 2026):**
> - Em 29 de novembro, a auditoria ao vivo detetou que um derivado recortado sem análise de IA própria apresentava `Captado (sem indícios de IA)` no resumo público mesmo quando a imagem original fora classificada como `Gerado por IA`. A correção em `backend/app/services/pecas_service.py` (decisão `PUB-02`) e o teste `test_rf29_derivado_herda_indicacao_ia_da_origem_no_resumo_publico` garantiram a herança da indicação de IA.
> - Em 11 de dezembro, adicionou-se o arranque automático idempotente do seed na própria API (`AUTO_SEED=true` em `backend/app/main.py`) para garantir que o sistema nunca arranca com a base de dados vazia mesmo fora do Docker, enriqueceu-se `backend/app/seed.py` com exemplos iniciais em `Devolvido ao fornecedor`, `Rejeitado`, `Arquivado`, notificações e auditoria, e corrigiu-se `EdicaoPage.tsx` para suportar pré-visualização e operações de vídeos aprovados (7.º teste Vitest verde).

### 5.2 Cobertura por Ficheiro de Teste Backend (`pytest`)

| Ficheiro de Teste | Requisitos Validados | N.º de Testes | Estado |
|---|---|---:|---|
| `tests/test_rf31_auth_rbac.py` | RF-31, RF-32, RF-33, RNF-06 (Argon2), RNF-07 (5 falhas e 30 min), RNF-08 (403 e auditoria), RNF-09 (pseudonimização) | 7 | PASSOU |
| `tests/test_rf01_submissao.py` | RF-01, RF-02 (E1), RF-03 (E3 duplicados), RF-04 (E4 atomicidade), RF-12 (E2 Análise pendente), RNF-06/RD-07 (cofre cifrado) | 6 | PASSOU |
| `tests/test_rf09_fontes_privacidade.py` | RF-09, RNF-05, RD-03, RL-03 (varrimento de BD, logs e auditoria sem identidade real; recusa de campos extra) | 3 | PASSOU |
| `tests/test_rf10_analise_ia.py` | RF-10, RF-12, RF-13 (nunca bloqueia só por IA), RI-07 (`DetetorIA`), RNF-16 (limiar configurável) | 4 | PASSOU |
| `tests/test_rf18_verificacao.py` | RF-18, RF-19 (incoerências), RF-20 (justificação Suspeito e bloqueio de lacunas), RF-21 (devolver e reenviar), RNF-10 (deteção 100 % Ed25519) | 3 | PASSOU |
| `tests/test_rf14_edicao_derivados.py` | RF-14 (recorte real Pillow e derivado Pendente; ramo só metadados), RF-15 (recusa sem acesso ou bloqueado com incoerência) | 3 | PASSOU |
| `tests/test_rf23_pecas_publicacao.py` | RF-23 (recusa indicando qual conteúdo impede; ligação automática à origem), RF-31 (visibilidade por participação na peça) | 2 | PASSOU |
| `tests/test_rf29_resumo_publico.py` | RF-29 (allowlist campo a campo sem identidades nem localização exata; herança da indicação de IA em derivados), RF-30 (`nao_verificado` e `retirado`), RI-04, RL-04 | 2 | PASSOU |
| `tests/test_rf24_invalidacao_bloqueio.py` | RF-24 (confirmação RI-05, bloqueio imediato, 403 na descarga, propagação Suspeito), RF-26 (notificações) | 1 | PASSOU |
| `tests/test_rf25_pecas_afetadas_ciclos.py` | RF-25 (3 níveis e 5 peças em < 60 s; ciclo deliberado `A -> B -> C -> A` sem repetições), RD-05 | 2 | PASSOU |
| `tests/test_rnf_desempenho_seguranca.py` | RNF-01 (grafo 25 níveis, ciclos e 15 peças em 10 corridas), RNF-02 (cadeia 50 registos Ed25519 em 5 corridas), RP-04 (seed idempotente) | 3 | PASSOU |
| `tests/test_state_machine.py` | Máquina de estados completa (12 estados exatos, 18 transições e guardas obrigatórias) | 4 | PASSOU |
| `tests/test_e2e_cenario_demo.py` | Fluxo completo dos 7 passos do cenário de demonstração de ponta a ponta | 1 | PASSOU |

### 5.3 Testes Automatizados de Frontend (`Vitest`: 7/7)

Ficheiro: `frontend/src/__tests__/gic_fluxos.test.tsx`

1. `RI-02`: Distinção textual de material captado, alterado por IA, gerado por IA e destaque `SUSPEITO` (**PASSOU**).
2. `RF-31` e `RNF-17`: Ecrã de login em português de Portugal com ligação pública sem conta (**PASSOU**).
3. `RF-18` e `RI-01`: Vista única do verificador renderizando origem, pseudónimo `Fonte-7F3A`, análise de IA, selo `Cadeia íntegra` e ações de parecer numa só página (**PASSOU**).
4. `RF-24` e `RI-05`: Modal de invalidação mantendo o botão desativado até preenchimento do motivo e marcação explícita da caixa de confirmação (**PASSOU**).
5. `RF-29`, `RI-04` e `RNF-14`: Página pública de conteúdo verificado exibindo origem, indicação de IA e organização sem expor `Fonte-*` nem dados internos (**PASSOU**).
6. `RF-30`: Página pública de conteúdo bloqueado exibindo o aviso `Conteúdo retirado pela redação` (**PASSOU**).
7. `RF-14`: Estúdio de edição adaptando operações ao tipo de média (seleciona `upload_derivado` e oculta operações de imagem Pillow em vídeos aprovados) (**PASSOU**).

### 5.4 Medições de Desempenho e Inferência Local (`RNF-01`, `RNF-02`, `RNF-03`)

| Requisito | Meta Especificada | Cenário Medido | Resultado Observado | Cumpre |
|---|---|---|---|:---:|
| **RNF-01** (`RF-25`) | `< 60 000 ms` (95 % dos pedidos) | Cadeia de 3 níveis e 5 peças (demo ao vivo, 11/12) | **3 ms** | **SIM** |
| **RNF-01** (`RF-25`) | `< 60 000 ms` (95 % dos pedidos) | Ciclo deliberado `A -> B -> C -> A` (demo ao vivo, 11/12) | **3 ms** | **SIM** |
| **RNF-01** (`RF-25`) | `< 60 000 ms` (95 % dos pedidos) | Grafo de carga: 25 níveis, ramificação, ciclo e 15 peças (10 corridas) | **< 100 ms** (100 % < 60 s) | **SIM** |
| **RNF-02** (`RF-18`) | `< 5 000 ms` (95 % dos pedidos, até 50 registos) | Vista única do verificador (demo ao vivo, 11/12) | **22 ms** | **SIM** |
| **RNF-02** (`RF-18`) | `< 5 000 ms` (cadeia de 50 registos Ed25519) | 5 corridas consecutivas com validação criptográfica completa | **< 200 ms** (100 % < 5 s) | **SIM** |
| **RNF-03** (`RF-10`) | `< 30 000 ms` imagem / `< 300 000 ms` vídeo (CPU) | Inferência real local `Ateeqq/ai-vs-human-image-detector` em CPU | Submissão completa ao vivo com carga inicial CPU (11/12): **2 519 ms** · Ref. isolada (27/11): imagem **422 ms**, vídeo MP4 (FFmpeg) **2 658 ms** | **SIM** |

> **Nota sobre interpretação de medições:** As latências na ordem dos milissegundos foram obtidas sobre uma base de dados sintética pequena em ambiente local. Demonstram eficiência algorítmica e ausência de gargalos estruturais, mas não substituem testes de carga sob concorrência real de produção (`RNF-04`).

### 5.5 Registo da Execução Ao Vivo dos 7 Passos (`scripts/verificar_demo_live.py`)

Saída registada em 11 de dezembro de 2026 contra FastAPI (`127.0.0.1:8000` via `.venv/Scripts/python.exe -m uvicorn` com auto-seed ativo), PostgreSQL 18.3 (`gic_db` na porta `5433`), modelo Hugging Face em CPU e proxy Vite (`127.0.0.1:5173`):

```text
[HEALTH OK] SPA, Proxy /api/health e OpenAPI /openapi.json acessíveis.
[PASSO 1 OK] id=45f721e5-9f40-41fc-a72a-41f95258b6be estado_inicial=Recebido estado_final=Pendente de verificação suspeito=True modelo=Ateeqq/ai-vs-human-image-detector prob=0.9998 duracao_ms=2519
[PASSO 2A OK] vista_ms=22 cadeia_integra=True incoerencias=1
[PASSO 2B OK] estado=Aprovado
[PASSO 3 OK] derivado=2e3f1cb1-da31-4d92-9665-64126f930630 estado=Pendente de verificação
[PASSO 4A OK] Publicação recusada com indicação explícita do derivado pendente.
[PASSO 4B OK] peca=13cebfae-8e06-4271-a09a-79aec91702d6 estado=publicada resumos=2
[PASSO 5 OK] estado_publico=verificado indicacao_ia=Gerado por IA org=Redação GIC (Organização de Comunicação Social)
[PASSO 6 OK] bloqueado=10bb7a20-ccbc-4e11-9fd4-1722f4fc175a derivados=3 pecas=5 publicadas=3 duracao_ms=3
[PASSO 6 CICLO OK] derivados_unicos=2 pecas=1 duracao_ms=3
[PASSO 7 OK] 403 confirmado para j2 e admin; registos_auditoria=12; acoes=['acesso_recusado', 'autenticacao', 'bloqueio_conteudo', 'criar_utilizador']
=== TODOS OS 7 PASSOS DO CENÁRIO DE DEMO VERIFICADOS AO VIVO COM SUCESSO ===
```

*(Após esta validação, a base de dados local `gic_db` foi reposta através do auto-seed para manter os dados iniciais limpos e prontos para a demonstração ao vivo.)*

---

## 6. Avaliação Consolidada por Requisito

| Requisito | Completamente | Parcialmente | Não aprovado | Comentários e Evidência |
|---|:---:|:---:|:---:|---|
| **RF-31** Autenticação e menor privilégio | `X` | | | 7 testes verdes em `test_rf31_auth_rbac.py` e verificação de visibilidade de participantes. |
| **RF-01** Submeter conteúdo, hash e 1.º registo | `X` | | | 6 testes verdes em `test_rf01_submissao.py`, cobrindo E1, E2, E3, E4 e cofre cifrado. |
| **RF-09** Pseudónimo estável da fonte | `X` | | | 3 testes verdes em `test_rf09_fontes_privacidade.py`, incluindo varrimento de BD, logs e auditoria. |
| **RF-10** Análise de IA e marca Suspeito | `X` | | | 4 testes verdes + inferência local real Hugging Face CPU (imagem e vídeo). |
| **RF-18** Vista única e parecer (`RNF-13`) | | `X` | | 100 % verificado a nível técnico e de desempenho (< 200 ms para 50 registos); falta apenas executar a sessão presencial de usabilidade com 5 utilizadores (`docs/teste_usabilidade.md`). |
| **RF-14** Operação de edição e derivados | `X` | | | 3 testes verdes (recorte real Pillow, ramo só metadados e recusa `RF-15` com incoerência). |
| **RF-23** Associar a peça e publicar | `X` | | | 2 testes verdes (recusa explícita de pendente/bloqueado e ligação automática às origens). |
| **RF-29** Resumo público (`RNF-14`, `RL-04`) | | `X` | | Allowlist estrita verificada e herança de IA em derivados confirmada (2/2 testes verdes em `test_rf29_resumo_publico.py` e Passo 5 ao vivo com `indicacao_ia=Gerado por IA`); falta apenas sessão presencial com 5 leitores (`docs/teste_usabilidade.md`). |
| **RF-24** Invalidar, bloquear e propagar | `X` | | | Confirmação explícita (`RI-05`), bloqueio imediato, 403 na descarga, propagação `Suspeito` e notificações (`RF-26`) verificados. |
| **RF-25** Identificar peças afetadas (`RNF-01`) | `X` | | | 3 níveis/5 peças (3 ms), ciclo `A -> B -> C -> A` (3 ms) e grafo de 25 níveis (< 100 ms). |
| **RF-16, RF-19, RF-33, RF-26** *(extras)* | `X` | | | Cadeia assinada Ed25519 (100 % deteção), incoerências automáticas, trilha de auditoria e notificações verificadas. |
| **RNF-18 / RP-02** Arranque Docker Compose | | `X` | | Ficheiros Docker, Nginx e entrypoint completos e revistos; falta teste de arranque numa máquina com Docker Engine ativo. |

---

## 7. Discussão, Riscos Residuais e Conclusão

### O protótipo está pronto para produção?

**Não para entrada imediata em produção real; sim para validação, demonstração ao vivo e aprovação da 3.ª entrega.**

O protótipo cumpre integralmente a lógica crítica, os mecanismos de privacidade desde a conceção, a cadeia de proveniência criptográfica, a execução 100 % local de IA e o desempenho da consulta recursiva de peças afetadas. Para transitar de protótipo evolutivo validado para um sistema de produção numa redação real, permanecem cinco ações objetivas e planeadas:

1. **Executar o arranque `docker compose up --build`** num servidor ou posto com Docker Engine e terminação TLS 1.2+ (`docker-compose.tls.yml`) — a revalidação completa de regressão (`ruff`, `mypy`, `pytest` 41/41, frontend 7/7 e demo ao vivo) ficou concluída em 11 de dezembro de 2026.
2. **Conduzir a sessão presencial de usabilidade com 5 participantes** segundo `docs/teste_usabilidade.md` para fechar formalmente `RNF-13` (≤ 5 min) e `RNF-14` (clareza para leitores) e incorporar o feedback qualitativo recolhido.
3. **Fechar com o cliente e o departamento jurídico as decisões em aberto** registadas em `docs/assuncoes_implementacao.md`, em especial a política formal de retenção e apagamento RGPD (`QA-4`), a política de acesso ao cofre de originais sensíveis (`PE-3`) e a calibração do limiar de IA com uma amostra real da redação (`QA-3`).
4. **Implementar as funcionalidades adiadas de prioridade Should** planeadas para a iteração seguinte: desfoque automático de rostos sensíveis (`RF-11` / `RL-02`). O painel de indicadores agregados da Direção (`RF-35` / `RNG-07`) foi implementado e dispõe de testes dedicados.
5. **Executar testes de carga e cópias de segurança operacionais** para comprovar capacidade sustentada (`RNF-04`: 500 submissões/dia), recuperação de desastres (`RNF-11`: RPO 24 h) e disponibilidade contínua do portal público (`RNF-12`: ≥ 99 %).
