# Plano de Implementação do Protótipo GIC (3.ª Entrega)

**Sistema:** GIC, Gestão e Integridade de Conteúdos Digitais  
**Equipa:** Grupo 3, Engenharia de Requisitos (LEI, Universidade da Madeira, 2026/2027)  
**Fonte de verdade:** `relatorio_2a_entrega.pdf` (v2.0) e `enunciado_projeto.pdf`

---

## 1. Âmbito e Ordem de Implementação (Dependências)

O protótipo implementa integralmente os **10 requisitos funcionais prioritários** (secção 9.3 do relatório), os **requisitos não funcionais Must** associados (`RNF-01`, `RNF-02`, `RNF-05`, `RNF-06`, `RNF-08`, `RNF-09`, `RNF-10`, `RNF-13`, `RNF-15`), e os extras de baixo custo que fecham a robustez do fluxo (`RF-16` cadeia assinada Ed25519, `RF-33` trilha de auditoria, `RF-19` deteção de incoerências simples e `RF-26` notificações internas de peças afetadas).

**Ordem por dependências fechadas:**  
`RF-31` -> `RF-01` -> `RF-09` -> `RF-10` -> `RF-18` -> `RF-14` -> `RF-23` -> `RF-29` -> `RF-24` -> `RF-25`.

**Explicitamente fora do âmbito do protótipo:** `RF-06` (captação offline), `RF-36` (exportação C2PA), `RF-11` na vertente de desfoque automático de rostos (mantém-se o campo `conteudo_sensivel` e o cofre cifrado `/storage/cofre` para `RNF-06`, `RD-04` e `RD-07`), comentários de leitores (`RC2` / `QA-2`), painel agregado de direção (`RF-35`) e análise de IA para texto e áudio.

---

## 2. Marcos de Implementação (M0 a M9)

| Marco | Objetivo | Requisitos Cobertos | Critério de Fecho |
|---|---|---|---|
| **M0** | Scaffolding do repositório, Docker Compose (`db`, `api`, `frontend`, proxy TLS opcional), `.env.example`, configuração Python 3.12 (`pyproject.toml`, `ruff`, `mypy`, `pytest`) e Frontend (`Vite`, React, TS strict, `eslint`, `vitest`) | RP-01, RP-02, RP-05, RNF-18 | Estrutura montada, linters configurados, commit M0 |
| **M1** | Esquema da BD PostgreSQL e Alembic, autenticação JWT/sessão, hash Argon2, 7 perfis, menor privilégio no servidor, bloqueio após 5 falhas, expiração 30 min e auditoria base | RF-31, RF-32, RF-33, RNF-06, RNF-07, RNF-08, RNF-09, UC-14 | Testes `test_rf31_*` verdes, migração Alembic aplicada em PostgreSQL real, commit M1 |
| **M2** | Submissão atómica de imagens (JPEG/PNG) e vídeos (MP4), validação real de formato e integridade (E1), SHA-256, deteção de duplicados (E3), `/storage/originais`, cofre cifrado `/storage/cofre` e 1.º registo da cadeia assinada Ed25519 | RF-01, RF-02, RF-03, RF-04, RF-16, RD-01, RD-02, RD-07, RD-09, UC-01 | Testes `test_rf01_*` verdes, commit M2 |
| **M3** | Gestão de fontes por pseudónimo estável (`Fonte-XXXX`, sem identidade real), máquina de estados completa (12 estados, 18 transições e guardas), interface isolada `DetetorIA` (`DetetorHuggingFace` local e `DetetorFake`), análise de imagem e vídeo (FFmpeg), marca `Suspeito` e estado `Análise pendente` com repetição | RF-09, RF-10, RF-12, RF-13, RNF-05, RNF-16, RI-07, RD-03, RD-04, UC-03 | Testes `test_rf09_*`, `test_rf10_*`, `test_state_machine_*` e varrimento anti-identidade verdes, commit M3 |
| **M4** | Vista única de verificação (abertura para `Em verificação`), verificação automática de integridade Ed25519 (`RNF-10`), deteção de incoerências (`RF-19`), registo de parecer (`aprovar`, `rejeitar`, `devolver`), exigência de justificação em `Suspeito`, bloqueio de aprovação com lacunas (`RF-20`) e reenvio pelo fornecedor (`RF-21`) | RF-18, RF-19, RF-20, RF-21, RNF-02, RNF-10, RI-01, RI-02, UC-05, UC-06 | Testes `test_rf18_*` e `test_rnf02_*` (50 registos < 5 s) verdes, commit M4 |
| **M5** | Registo de operação de edição sobre conteúdo `Aprovado` (recorte real com Pillow no servidor, ajuste, conversão, upload derivado e só metadados), criação de derivado em `Pendente de verificação` com relação N:N `derivacoes`, recusa e incoerência para utilizador sem acesso ou conteúdo bloqueado (`RF-15`) | RF-14, RF-15, RD-05, UC-04 | Testes `test_rf14_*` verdes, commit M5 |
| **M6** | Gestão mínima de peças, participantes (visibilidade `RF-31`), associação de conteúdos e antecessores, autorização de publicação condicionada a todos os conteúdos `Aprovados` e não `Bloqueados` (indica qual impede), geração do resumo público sem login, sem identidades nem localização exata e com herança de IA em derivados | RF-23, RF-29, RF-30, RD-06, RI-04, RNF-14, RL-04, UC-07, UC-10 | Testes `test_rf23_*` e `test_rf29_*` verdes, commit M6 |
| **M7** | Invalidação com confirmação explícita e motivo, bloqueio imediato (sem descarga nem reutilização), propagação de `Suspeito` aos derivados, consulta recursiva PostgreSQL `WITH RECURSIVE` com deteção de ciclos para peças afetadas (< 60 s) e notificações internas (`RF-26`) | RF-24, RF-25, RF-26, RNF-01, RI-05, RD-05, UC-08, UC-09 | Testes `test_rf24_*` e `test_rf25_*` (3 níveis, 5 peças, ciclo deliberado e benchmark < 60 s) verdes, commit M7 |
| **M8** | Frontend React e TypeScript completo (vistas por perfil, página pública WCAG 2.1 AA, responsividade ≥ 360 px, PT-PT, modal de confirmação `RI-05`, painel de auditoria e configurações de admin), script de seed idempotente com dados sintéticos, testes Vitest e validação E2E | RNF-13, RNF-14, RNF-15, RNF-16, RNF-17, RI-01 a RI-08, RP-04 | `npm run lint`, `tsc --noEmit`, `vitest run`, `vite build` e script E2E verdes, commit M8 |
| **M9** | Documentação final da 3.ª entrega: `README.md`, `docs/criterios_aceitacao.md`, `docs/mapeamento_elementos_requisitos.md`, `docs/guiao_demo.md`, `docs/teste_usabilidade.md`, `docs/resultados_testes.md` e `docs/assuncoes_implementacao.md` | Entregáveis 3.ª entrega | Todos os documentos revistos e coerentes com código e testes reais, commit M9 |

---

## 3. Estrutura de Pastas

```text
.
├── .env.example
├── .gitignore
├── docker-compose.yml              # Serviços: db, api, frontend (arranque único)
├── docker-compose.tls.yml          # Overlay opcional com terminação TLS 1.2+ (RNF-06)
├── README.md                       # Arranque, cargos, credenciais demo, testes, seed
├── docs/
│   ├── plano_implementacao.md      # Plano técnico, arquitetura, esquema da BD e marcos M0 a M9
│   ├── assuncoes_implementacao.md  # Natureza do protótipo, decisões, TBDs e riscos residuais
│   ├── criterios_aceitacao.md      # Critérios globais, rejeição, conflitos e grelha por RF
│   ├── mapeamento_elementos_requisitos.md  # Rastreabilidade bidirecional, RNFs e mapa de navegação
│   ├── guiao_demo.md               # Guião de apresentação (10 min + 5 min defesa) e demonstração
│   ├── teste_usabilidade.md        # Protocolo RNF-13 e RNF-14 (5 utilizadores, grelha e entrevista)
│   └── resultados_testes.md        # Plano e relatório real de testes, medições e prontidão
├── infra/
│   └── nginx/
│       ├── default.conf            # Proxy SPA e /api -> api:8000
│       └── tls.conf                # Configuração TLS 1.2 e TLS 1.3 (RNF-06)
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml              # Dependências, ruff, mypy, pytest
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   │       └── 0001_esquema_inicial.py
│   ├── app/
│   │   ├── main.py                 # FastAPI app, OpenAPI, middlewares, handlers RI-06
│   │   ├── config.py               # Settings Pydantic via env (.env)
│   │   ├── database.py             # Engine SQLAlchemy 2 e SessionLocal
│   │   ├── models/                 # Modelos ORM PostgreSQL (15 tabelas)
│   │   ├── schemas/                # DTOs Pydantic v2 (inclui allowlist pública estrita)
│   │   ├── domain/                 # state_machine, crypto, auth, rbac, chain, incoerencias, ai/
│   │   ├── services/               # Casos de uso (submissão, verificação, edição, peças, invalidação)
│   │   ├── routers/                # Endpoints FastAPI (/api/auth, /conteudos, /fontes, /pecas, /publico, /admin, /notificacoes)
│   │   └── seed.py                 # Script de seed idempotente (dados sintéticos RP-04)
│   └── tests/                      # Suites pytest sobre PostgreSQL real (41 testes)
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── tsconfig.json               # strict: true
    ├── vite.config.ts
    ├── eslint.config.js
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx
        ├── api/                    # Cliente HTTP tipado (única ligação via API OpenAPI)
        ├── auth/                   # Contexto de autenticação e proteção de rotas
        ├── components/             # Badges textuais (RI-02), Layout responsivo, Modal RI-05
        ├── pages/                  # Login, Painel, Submeter, Verificar, Editar, Peças, Afetadas, ResumoPublico, Admin
        └── __tests__/              # Testes de interface com Vitest e Testing Library
```

---

## 4. Esquema da Base de Dados (PostgreSQL)

Todas as chaves primárias principais são UUID (ou inteiro sequencial para registos de auditoria e notificações), com transações ACID e índices nas colunas de consulta crítica (`hash_sha256`, `estado`, `origem_id`, `derivado_id`, `conteudo_id`).

1. **`utilizadores`:** `id` (UUID PK), `email` (VARCHAR UNIQUE NOT NULL), `nome` (VARCHAR NOT NULL), `password_hash` (TEXT NOT NULL, Argon2), `perfil` (ENUM 7 perfis), `ativo` (BOOL DEFAULT true), `pseudonimizado` (BOOL DEFAULT false), `tentativas_falhadas` (INT DEFAULT 0), `bloqueado_ate` (TIMESTAMPTZ NULL), `criado_em` (TIMESTAMPTZ).
2. **`sessoes`:** `id` (UUID PK), `utilizador_id` (UUID FK para `utilizadores.id`), `token_jti` (VARCHAR UNIQUE NOT NULL), `criado_em`, `ultima_atividade_em` (TIMESTAMPTZ NOT NULL), `expira_em`, `ativa` (BOOL DEFAULT true).
3. **`fontes`** (`RD-03`, `RNF-05`, estritamente sem campos de identidade real): `id` (UUID PK), `pseudonimo` (VARCHAR(32) UNIQUE NOT NULL, ex.: `Fonte-7F3A`), `nivel_risco` (ENUM `baixo`, `medio`, `alto`), `criado_em` (TIMESTAMPTZ).
4. **`conteudos`** (`RD-01`): `id` (UUID PK), `titulo`, `nome_ficheiro_original`, `caminho_ficheiro`, `armazenado_em_cofre`, `tipo_media` (`imagem`, `video`, `audio`, `texto`), `mime_type`, `tamanho_bytes`, `hash_sha256` (CHAR(64) UNIQUE NOT NULL), `data_captacao`, `local_captacao` (acesso restrito `RD-06`), `local_geral` (região pública), `origem_declarada`, `ferramenta_declarada`, `operacoes_previas_declaradas`, `estado` (12 estados), `suspeito`, `bloqueado_por_propagacao`, `motivo_bloqueio`, `bloqueado_por_id`, `bloqueado_em`, `fonte_id`, `submetido_por_id`, `criado_em`, `atualizado_em`.
5. **`derivacoes`** (`RD-05`, relação N:N «deriva de»): `id` (UUID PK), `origem_id`, `derivado_id`, `operacao_id`, `criado_em`, `UNIQUE(origem_id, derivado_id)`.
6. **`operacoes`** (`RD-02`, `RF-16`, append-only encadeada por hash e assinada Ed25519): `id`, `conteudo_id`, `ordem`, `tipo`, `autor_id`, `autor_sistema`, `data_hora`, `detalhes` (JSONB), `hash_antes`, `hash_depois`, `registo_anterior_id`, `hash_anterior`, `hash_registo`, `assinatura` (base64 Ed25519).
7. **`analises_ia`** (`RD-04`): `id`, `conteudo_id`, `probabilidade_ia`, `limiar_aplicado`, `classificacao`, `conteudo_sensivel`, `modelo_nome`, `modelo_versao`, `detalhes` (JSONB), `duracao_ms`, `analisado_em`.
8. **`incoerencias`** (`RF-19`, `RF-15`): `id`, `conteudo_id`, `tipo`, `gravidade`, `descricao`, `resolvida`, `explicacao_resolucao`, `resolvida_por_id`, `detetada_em`.
9. **`pecas`** (`RF-23`): `id`, `titulo`, `descricao`, `estado` (`rascunho`, `publicada`, `em_revisao`), `responsavel_id`, `autorizado_por_id`, `publicado_em`, `criado_em`.
10. **`peca_conteudos`:** `peca_id`, `conteudo_id`, `direto` (`false` indica ligação automática a conteúdo de origem de um derivado), `associado_em`.
11. **`peca_participantes`** (visibilidade `RF-31`): `peca_id`, `utilizador_id`.
12. **`resumos_publicos`** (`RF-29`, snapshot gerado na publicação): `id`, `conteudo_id`, `peca_id`, `origem_geral`, `operacoes_gerais` (JSONB), `indicacao_ia`, `organizacao_responsavel`, `regiao_geral`, `gerado_em`.
13. **`auditoria`** (`RF-33`, `RNF-08`): `id` (BIGSERIAL PK), `data_hora`, `utilizador_id`, `perfil`, `acao`, `recurso`, `resultado` (`sucesso`, `recusado`, `erro`), `detalhes` (JSONB), `ip_origem`.
14. **`configuracoes_sistema`** (`RNF-16`, `RD-09`): `chave`, `valor`, `descricao`, `atualizado_por_id`, `atualizado_em`. Chaves iniciais: `limiar_probabilidade_ia = "0.5"`, `intervalo_maximo_horas = "72"`, `formatos_aceites = "jpg,jpeg,png,mp4"`, `organizacao_responsavel = "Redação GIC (Organização de Comunicação Social)"`.
15. **`notificacoes`** (`RF-26`, `RF-22`): `id`, `destinatario_id`, `tipo`, `titulo`, `mensagem`, `conteudo_id`, `peca_id`, `lida`, `criado_em`.

---

## 5. Lista de Endpoints da API (FastAPI)

| Método e Caminho | Requisitos | Perfis Autorizados | Descrição |
|---|---|---|---|
| `GET /api/health` | RNF-18 | Público | Estado da API e ligação à BD |
| `POST /api/auth/login` | RF-31, RNF-07 | Público | Autentica (Argon2), cria sessão e bloqueia após 5 falhas |
| `POST /api/auth/logout` | RF-31, UC-14 | Qualquer autenticado | Encerra sessão ativa |
| `GET /api/auth/me` | RF-31 | Qualquer autenticado | Perfil e dados do utilizador autenticado |
| `GET /api/fontes` | RF-09 | `fornecedor`, `verificador`, `editor_responsavel` | Lista pseudónimos e níveis de risco (sem identidade) |
| `POST /api/fontes` | RF-09 | `fornecedor` | Cria nova fonte confidencial com pseudónimo `Fonte-XXXX` |
| `POST /api/conteudos` | RF-01 a RF-04, RF-09, RF-10 | `fornecedor` | Submete imagem/vídeo (multipart), valida, calcula SHA-256, grava atomicamente (`Recebido`) e executa análise IA |
| `GET /api/conteudos` | RF-31 | Todos internos exceto `administrador` e `direcao` | Lista conteúdos filtrada por menor privilégio no servidor |
| `GET /api/conteudos/{id}` | RF-31, RF-18, RD-06 | Conforme perfil (bloqueado para `administrador`) | Detalhe do conteúdo com restrição de localização exata |
| `GET /api/conteudos/{id}/ficheiro` | RF-24, RF-31 | Perfis com acesso ao conteúdo | Descarrega/mostra ficheiro; recusa (`403`) se `Bloqueado` |
| `POST /api/conteudos/{id}/reanalisar` | RF-10, RF-12 | `verificador`, `editor_responsavel`, `fornecedor` (dono) | Repete análise IA em conteúdos `Análise pendente` |
| `POST /api/conteudos/{id}/abrir-verificacao` | RF-18, RF-19, RNF-10 | `verificador` | Abre vista única, verifica integridade Ed25519 e incoerências, transita para `Em verificação` |
| `GET /api/conteudos/{id}/verificacao` | RF-18, RI-01, RNF-02 | `verificador` | Devolve payload consolidado da vista única em 1 pedido (< 5 s) |
| `POST /api/conteudos/{id}/parecer` | RF-18, RF-20, RF-21 | `verificador` | Regista `aprovar`, `rejeitar` (motivo) ou `devolver` (pedido de esclarecimento) |
| `POST /api/conteudos/{id}/reenviar` | RF-21, RF-18 | `fornecedor` (dono) | Reenvia informação adicional de conteúdo devolvido para `Pendente de verificação` |
| `POST /api/conteudos/{id}/incoerencias/{inc_id}/explicar` | RF-20, RF-19 | `verificador` | Regista explicação humana para aviso não crítico |
| `POST /api/conteudos/{id}/operacoes` | RF-14, RF-15, RF-16 | `editor_imagem` | Regista operação (recorte Pillow, ajuste, conversão, upload derivado ou metadados) e cria derivado |
| `POST /api/conteudos/{id}/invalidar` | RF-24, RF-25, RI-05 | `verificador`, `editor_responsavel` | Invalida com confirmação explícita e motivo, bloqueia, propaga `Suspeito` e devolve peças afetadas |
| `GET /api/conteudos/{id}/pecas-afetadas` | RF-25, RNF-01 | `verificador`, `editor_responsavel` | Consulta recursiva `WITH RECURSIVE` sem ciclos e duração em ms |
| `GET /api/pecas` | RF-23, RF-31 | `editor_responsavel`, `verificador`, `fornecedor` (participante), `arquivo` | Lista peças segundo menor privilégio |
| `POST /api/pecas` | RF-23 | `editor_responsavel` | Cria nova peça mínima (título, descrição e participantes) |
| `GET /api/pecas/{id}` | RF-23, RF-31 | Perfis autorizados | Detalhe da peça e conteúdos associados |
| `POST /api/pecas/{id}/conteudos` | RF-23 | `editor_responsavel` | Associa conteúdo e regista ligação automática às origens dos derivados |
| `DELETE /api/pecas/{id}/conteudos/{cid}` | RF-23 | `editor_responsavel` | Remove conteúdo de peça em rascunho |
| `POST /api/pecas/{id}/publicar` | RF-23, RF-29 | `editor_responsavel` | Autoriza publicação se todos `Aprovados` e não `Bloqueados`; gera resumos públicos |
| `GET /api/publico/conteudos/{id}` | RF-29, RF-30, RI-04, RD-06 | Público (sem login) | Resumo público de origem (allowlist estrita; `retirado` e `nao_verificado`) |
| `GET /api/publico/pecas/{id}` | RF-29, RF-30, RI-04 | Público (sem login) | Resumo público da peça e dos seus conteúdos |
| `GET /api/admin/utilizadores` | RF-31, RF-32 | `administrador` | Lista utilizadores |
| `POST /api/admin/utilizadores` | RF-32 | `administrador` | Cria utilizador com perfil |
| `PATCH /api/admin/utilizadores/{id}` | RF-32, RNF-09 | `administrador` | Altera perfil, desativa ou pseudonimiza (impede desativar último admin) |
| `GET /api/admin/configuracoes` / `PUT` | RNF-16, RD-09 | `administrador` | Consulta e atualiza limiar IA, intervalo de incoerência e formatos aceites |
| `GET /api/admin/auditoria` | RF-33, RNF-08 | `administrador` | Consulta trilha de auditoria (autenticações, recusas, bloqueios e alterações) |
| `GET /api/notificacoes` / `PATCH /{id}/lida` | RF-26 | Qualquer autenticado | Lista e marca notificações internas como lidas |

---

## 6. Páginas do Frontend (React e TypeScript)

Interface responsiva a partir de **360 px** (`RNF-15`), inteiramente em **português de Portugal** (`RNF-17`), com distinção textual e visual para estado, IA e marca `Suspeito` (`RI-02`).

1. **`/login`:** Autenticação (`RF-31`, `UC-14`) e lista opcional colapsável de contas de demonstração.
2. **`/`:** Painel principal adaptado ao perfil autenticado, com filtros, pesquisa, atalhos e notificações internas (`RF-26`).
3. **`/submeter`:** Formulário de submissão de imagem ou vídeo (`accept` com suporte a câmara e galeria móvel `RI-03`), seleção ou criação de fonte confidencial (`RF-09`) e declaração de origem (`RF-01`, `RF-07`).
4. **`/conteudos/:id/verificar`:** Vista única do verificador (`RF-18`, `RI-01`, `RNF-13`) com pré-visualização, origem declarada, pseudónimo e risco, resultado de IA em destaque textual, percurso cronológico com selo Ed25519, alertas de incoerências, separadores de parecer (`Aprovar`, `Devolver`, `Rejeitar`) e botão `Invalidar` (`RF-24`).
5. **`/conteudos/:id/editar`:** Estúdio de edição do `editor_imagem` (`RF-14`) com recorte Pillow no servidor, ajuste, conversão, envio de ficheiro derivado e edição só de metadados.
6. **`/pecas`:** Gestão de peças do `editor_responsavel` (`RF-23`) com criação expansível, participantes, associação de conteúdos, publicação condicionada com erro explícito e ligação direta para a página pública (`RF-29`).
7. **`/conteudos/:id/afetadas`:** Painel de invalidação (com modal de confirmação explícita e motivo obrigatório `RI-05`), derivados por nível, lista de peças afetadas e tempo medido (`RF-24`, `RF-25`, `RNF-01`).
8. **`/publico`, `/publico/conteudos/:id` e `/publico/pecas/:id`:** Portal público do leitor (`RF-29`, `RF-30`, `RI-04`, `RNF-14`), autónomo sem barra interna nem pedido de login, WCAG 2.1 AA, linguagem simples e estados `Retirado` ou `Origem não verificada`.
9. **`/admin`:** Painel exclusivo do `administrador` (`RF-31`, `RF-32`, `RF-33`, `RNF-16`) em 3 separadores (`Utilizadores`, `Configurações` e `Auditoria`), sem acesso a conteúdos de fontes.

---

## 7. Estratégia de Testes e Qualidade

- **Testes automatizados backend (`pytest` sobre PostgreSQL real):**
  - Suite por requisito prioritário com o identificador no nome (`test_rf31_*`, `test_rf01_*`, `test_rf09_*`, `test_rf10_*`, `test_rf18_*`, `test_rf14_*`, `test_rf23_*`, `test_rf29_*`, `test_rf24_*`, `test_rf25_*`).
  - Validação completa da máquina de estados (12 estados, 18 transições e guardas).
  - Varrimento anti-fuga de privacidade em colunas, linhas da BD, logs e auditoria (`test_rf09_*`).
  - Inspeção campo a campo do JSON público e teste de herança da indicação de IA em derivados (`test_rf29_*`).
  - Ciclo deliberado `A -> B -> C -> A` em `derivacoes` e cenário de 3 níveis com 5 peças (`test_rf25_*`).
  - Benchmarks automatizados de `RNF-01` (< 60 s em 25 níveis) e `RNF-02` (< 5 s em 50 operações) e deteção de 100 % de adulteração Ed25519 (`RNF-10`).
- **Testes automatizados frontend (`Vitest` e Testing Library):**
  - Componentes e fluxos críticos: login, distinção textual `RI-02`, vista única do verificador, modal de confirmação `RI-05` e página pública sem dados sensíveis.
- **Verificação E2E ao vivo e qualidade estática:** `scripts/verificar_demo_live.py`, `ruff check`, `mypy`, `tsc --noEmit`, `eslint` e `vite build`.
