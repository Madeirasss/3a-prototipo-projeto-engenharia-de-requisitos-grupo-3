# Mapeamento Elementos do Sistema e Requisitos (GIC, 3.ª Entrega)

**Sistema:** GIC, Sistema de Gestão e Integridade de Conteúdos Digitais (Grupo 3, LEI, Universidade da Madeira)  
Este documento assegura a rastreabilidade bidirecional completa do protótipo: liga cada elemento real implementado aos requisitos que concretiza (Parte 1), traça cada requisito para trás até à sua origem de negócio e utilizador e para a frente até ao código e testes com estado explícito (Parte 2), documenta a concretização arquitetural dos requisitos não funcionais externos e internos (Parte 3) e apresenta o mapa de navegação e diálogo das interfaces (Parte 4).

---

## Parte 1: Elementos do Sistema para Requisitos

### 1.1 Contentores e Infraestrutura (Docker e Nginx)

| Elemento | Descrição breve | Requisitos respondidos |
|---|---|---|
| `docker-compose.yml` (`db`, `api`, `frontend`) | Orquestração dos 3 serviços com arranque num único comando (`docker compose up --build`), verificações de saúde e volumes persistentes (`gic_pgdata`, `gic_storage`, `gic_hf_cache`). | RP-02, RNF-18, RNF-11 |
| `docker-compose.tls.yml` e `infra/nginx/tls.conf` | Configuração opcional com terminação HTTPS restrita a TLS 1.2 e TLS 1.3 com cifras modernas. | RNF-06 |
| `backend/Dockerfile` e `backend/entrypoint.sh` | Imagem Python 3.12 com FFmpeg, PyTorch CPU, execução automática de migrações Alembic e seed idempotente. | RP-01, RP-02, RP-05, RP-06, RNF-18 |
| `frontend/Dockerfile` e `frontend/nginx.conf` | Build multi-stage com Node 22 (apenas compilação) e servidor Nginx a servir a SPA e o proxy `/api` para `api:8000`. | RP-01, RI-08, RNF-15 |
| `.env.example` | Modelo de variáveis de ambiente sem segredos em código. | RNF-06, RP-03 |

### 1.2 Base de Dados PostgreSQL (`alembic/versions/0001_esquema_inicial.py` e `app/models/`)

| Tabela | Descrição breve | Requisitos respondidos |
|---|---|---|
| `utilizadores` | Contas internas, palavra-passe Argon2, 7 perfis, contador de falhas, bloqueio temporário e indicador de pseudonimização RGPD. | RF-31, RF-32, RNF-06, RNF-07, RNF-09, UC-14, UC-11 |
| `sessoes` | Sessões ativas ligadas ao identificador `jti` do token JWT com registo da última atividade para expiração aos 30 minutos e encerramento no logout. | RF-31, RNF-07, UC-14 |
| `fontes` | Fontes confidenciais contendo estritamente `id`, `pseudonimo` único (`Fonte-XXXX`), `nivel_risco` e data de criação (inexistência física de coluna para identidade real). | RF-09, RNF-05, RD-03, RL-03 |
| `conteudos` | Registo de imagens e vídeos com UUID, SHA-256 único, data e localização exata restrita, região geral pública, origem declarada, estado (12 estados), atributo `suspeito`, ligação a `fontes` e metadados de bloqueio. | RF-01, RF-03, RF-05, RF-07, RF-10, RF-14, RF-24, RD-01, RD-06 |
| `derivacoes` | Relação N:N «deriva de» (`origem_id`, `derivado_id`, `operacao_id`) indexada para travessia recursiva `WITH RECURSIVE`. | RF-14, RF-23, RF-25, RD-05, RNF-01 |
| `operacoes` | Cadeia imutável append-only de todas as operações com `ordem`, autor interno ou sistema, hashes antes e depois, `hash_anterior`, `hash_registo` e assinatura Ed25519. | RF-01, RF-14, RF-16, RF-18, RF-23, RF-24, RD-02, RD-08, RNF-10 |
| `analises_ia` | Resultados das análises locais de IA: probabilidade, limiar aplicado, classificação textual, `conteudo_sensivel`, nome e versão do modelo, duração e detalhe por frame. | RF-10, RF-12, RF-13, RD-04, UC-03 |
| `incoerencias` | Incoerências detetadas automaticamente (acesso sem permissão, conteúdo bloqueado, intervalo acima do limiar, divergência IA, EXIF e quebra de cadeia) e eventual explicação humana. | RF-08, RF-15, RF-19, RF-20, UC-06 |
| `pecas` | Entidade editorial mínima com título, descrição, estado, responsável, autorizador e data de publicação. | RF-23, RF-25, UC-07 |
| `peca_conteudos` | Associação N:N entre peças e conteúdos distinguindo conteúdos diretos (`direto=true`) e antecessores de derivados (`direto=false`). | RF-23, RF-25 |
| `peca_participantes` | Jornalistas participantes numa peça para aplicar a visibilidade de menor privilégio. | RF-31, RF-23 |
| `resumos_publicos` | Snapshot público persistido na publicação com origem geral, operações gerais, indicação textual de IA (incluindo herança em derivados), organização responsável e região geral. | RF-29, RD-06, RL-04, UC-07, UC-10 |
| `auditoria` | Trilha de auditoria append-only de autenticações, acessos recusados, alterações de perfil ou configuração, acessos ao cofre e bloqueios. | RF-33, RNF-08, RF-31, RF-24 |
| `configuracoes_sistema` | Parâmetros ajustáveis pelo administrador sem alterar código (`limiar_probabilidade_ia`, `intervalo_maximo_horas`, `formatos_aceites`, `organizacao_responsavel`). | RNF-16, RD-09, RF-10, RF-19, RF-29 |
| `notificacoes` | Alertas internos para editores responsáveis de peças afetadas e para fornecedores de conteúdos devolvidos. | RF-26, RF-22 |

### 1.3 Módulos de Domínio e Serviços Backend (`backend/app/`)

| Módulo | Descrição breve | Requisitos respondidos |
|---|---|---|
| `app/main.py` | Aplicação FastAPI, documentação OpenAPI (`/docs`), CORS, `/api/health` e gestores de erro em português de Portugal sem exposição de dados internos. | RI-06, RI-08, RNF-17, RNF-18 |
| `app/domain/state_machine.py` | Máquina de estados autoritativa (12 estados, 18 transições e guardas); ponto único de alteração de `conteudo.estado`. | RF-01, RF-10, RF-12, RF-14, RF-18, RF-20, RF-23, RF-24 |
| `app/domain/crypto.py` | Cálculo SHA-256, assinatura e verificação Ed25519 e cifra simétrica Fernet em repouso para `/storage/cofre`. | RF-01, RF-16, RNF-06, RNF-10, RD-07 |
| `app/domain/chain.py` | Acrescenta registos encadeados por hash e assinados Ed25519 e verifica integralmente a consistência da cadeia. | RF-01, RF-14, RF-16, RNF-10, RD-02 |
| `app/domain/auth.py` | Hashing Argon2, emissão e validação JWT ligada à tabela `sessoes`, bloqueio após 5 falhas, timeout de 30 minutos e escrita em `auditoria`. | RF-31, RF-33, RNF-06, RNF-07, UC-14 |
| `app/domain/rbac.py` | Dependências FastAPI de autorização por perfil no servidor, filtragem por menor privilégio, proteção de localização exata e auditoria de recusas. | RF-31, RNF-08, RD-06, RN-10 |
| `app/domain/storage.py` | Validação real de formato e integridade (Pillow para JPEG/PNG, cabeçalho ISO BMFF e OpenCV para MP4), gravação em `/storage/originais` e `/storage/cofre` cifrado. | RF-01, RF-02, RF-04, RD-07, RD-09, RNF-06 |
| `app/domain/config_service.py` | Leitura e atualização validada de `configuracoes_sistema`. | RNF-16, RD-09, RF-10, RF-19 |
| `app/domain/incoerencias.py` | Deteção automática ao abrir verificação: quebra na cadeia Ed25519, intervalo acima do limiar, divergência entre declaração e IA e metadados EXIF incompatíveis. | RF-08, RF-19, RF-20, RNF-10, UC-06 |
| `app/domain/ai/base.py` e `factory.py` | Interface abstrata `DetetorIA` e fábrica isolada que permite trocar de modelo sem alterar os serviços de domínio. | RF-10, RI-07, RP-06 |
| `app/domain/ai/huggingface.py` | Detetor local em CPU com Hugging Face (`Ateeqq/ai-vs-human-image-detector`, Apache-2.0), controlo de timeout e extração de frames MP4 via FFmpeg/OpenCV. | RF-10, RF-12, RF-13, RD-04, RP-05, RP-06, RNF-03 |
| `app/domain/ai/fake.py` | Implementação determinística de `DetetorIA` para testes automatizados e simulação controlada de falhas e limiares. | RF-10, RF-12, RI-07, RP-04 |
| `app/services/fontes_service.py` | Geração de pseudónimos únicos `Fonte-XXXX` e listagem de fontes confidenciais. | RF-09, RNF-05, RD-03 |
| `app/services/submissao_service.py` | Orquestração atómica do UC-01 (validação, SHA-256, duplicados, gravação `Recebido` e 1.º registo da cadeia, seguindo-se UC-03 com repetição). | RF-01, RF-02, RF-03, RF-04, RF-07, RF-09, RF-10, RF-12, RF-13 |
| `app/services/verificacao_service.py` | Vista única consolidada, transição para `Em verificação`, explicação de incoerências, pareceres e reenvio pelo fornecedor. | RF-18, RF-19, RF-20, RF-21, RF-22, RNF-02, RNF-10 |
| `app/services/edicao_service.py` | Registo de operações de edição (recorte Pillow, ajuste, conversão, envio de derivado e atualização de metadados), criação de derivado em `Pendente de verificação` e guardas de bloqueio. | RF-14, RF-15, RF-16, RD-05, UC-04 |
| `app/services/pecas_service.py` | Gestão de peças, associação automática de antecessores, publicação condicionada e geração/consulta do resumo público com herança da indicação de IA em derivados. | RF-23, RF-29, RF-30, RD-06, RL-04, UC-07, UC-10 |
| `app/services/invalidacao_service.py` | Invalidação com confirmação explícita e motivo, bloqueio imediato, propagação de `Suspeito`, travessia recursiva anti-ciclos (< 60 s) e notificações. | RF-24, RF-25, RF-26, RNF-01, RI-05 |
| `app/seed.py` | Seed idempotente 100 % sintético (executado automaticamente via `entrypoint.sh` e `AUTO_SEED` no arranque) com 8 contas, 3 fontes, cadeia de 3 níveis e 5 peças, ciclo `A -> B -> C -> A`, vídeo MP4, conteúdo `Suspeito`, item devolvido com notificação, rejeitado, arquivado e auditoria inicial. | RP-04, RF-01 a RF-33 |

### 1.4 Endpoints da API REST (`backend/app/routers/`)

| Router e Endpoints | Requisitos respondidos |
|---|---|
| `routers/auth.py`: `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` | RF-31, RF-33, RNF-06, RNF-07, UC-14 |
| `routers/fontes.py`: `GET /api/fontes`, `POST /api/fontes` | RF-09, RD-03, RNF-05 |
| `routers/conteudos.py`: `POST /api/conteudos`, `GET /api/conteudos`, `GET /api/conteudos/{id}`, `GET /api/conteudos/{id}/ficheiro`, `POST /api/conteudos/{id}/reanalisar` | RF-01 a RF-04, RF-07, RF-10, RF-12, RF-24, RF-31, RNF-06, RNF-08, RD-06 |
| `routers/conteudos.py`: `POST /api/conteudos/{id}/abrir-verificacao`, `GET /api/conteudos/{id}/verificacao`, `POST /api/conteudos/{id}/incoerencias/{inc_id}/explicar`, `POST /api/conteudos/{id}/parecer`, `POST /api/conteudos/{id}/reenviar` | RF-18, RF-19, RF-20, RF-21, RF-22, RNF-02, RNF-10, RI-01, UC-05, UC-06 |
| `routers/conteudos.py`: `POST /api/conteudos/{id}/operacoes` | RF-14, RF-15, RF-16, UC-04 |
| `routers/conteudos.py`: `POST /api/conteudos/{id}/invalidar`, `GET /api/conteudos/{id}/pecas-afetadas` | RF-24, RF-25, RF-26, RNF-01, RI-05, UC-08, UC-09 |
| `routers/pecas.py`: `GET/POST /api/pecas`, `GET /api/pecas/{id}`, `GET /api/pecas/fornecedores-disponiveis`, `POST/DELETE /api/pecas/{id}/conteudos`, `POST /api/pecas/{id}/publicar` | RF-23, RF-29, RF-31, UC-07 |
| `routers/publico.py`: `GET /api/publico/conteudos/{id}`, `GET /api/publico/pecas/{id}`, `GET /api/publico/pecas` | RF-29, RF-30, RI-04, RD-06, RNF-05, RL-04, UC-10 |
| `routers/admin.py`: `GET/POST/PATCH /api/admin/utilizadores`, `GET/PUT /api/admin/configuracoes`, `GET /api/admin/auditoria` | RF-31, RF-32, RF-33, RNF-08, RNF-09, RNF-16, UC-11 |
| `routers/notificacoes.py`: `GET /api/notificacoes`, `PATCH /api/notificacoes/{id}/lida` | RF-26, RF-22 |

### 1.5 Frontend React e TypeScript (`frontend/src/`)

| Elemento Frontend | Descrição breve | Requisitos respondidos |
|---|---|---|
| `api/client.ts` e `types/api.ts` | Cliente HTTP tipado em modo estrito e tratamento unificado de erros em português de Portugal (`motivo` e `acao_sugerida`). | RI-06, RI-08, RNF-17 |
| `auth/AuthContext.tsx` e `pages/LoginPage.tsx` | Gestão de sessão autenticada, guarda de rotas internas e ecrã de autenticação com lista colapsável de contas de demonstração. | RF-31, UC-14, RNF-15, RNF-17 |
| `components/Layout.tsx` e `styles.css` | Estrutura responsiva a partir de 360 px, ligação de salto para acessibilidade, navegação adaptada ao perfil e identidade visual uniforme. | RNF-14, RNF-15, RNF-17, RF-31 |
| `components/Badges.tsx` | Distinção textual e visual de alto contraste para os 12 estados, classificação de IA e destaque `SUSPEITO`. | RI-02, RNF-14 |
| `components/ModalInvalidacao.tsx` | Diálogo modal acessível que bloqueia a confirmação até existir motivo escrito e marcação explícita da caixa de confirmação. | RF-24, RI-05 |
| `pages/ConteudosPage.tsx` | Painel principal filtrado por menor privilégio, pesquisa, filtros de estado, notificações internas, repetição de análise IA e reenvio de devolvidos. | RF-31, RF-12, RF-21, RF-26 |
| `pages/SubmeterPage.tsx` | Formulário desktop e móvel (`capture="environment"`), seleção ou criação de pseudónimo de fonte e declaração de origem. | RF-01, RF-07, RF-09, RI-03, RNF-15 |
| `pages/VerificacaoPage.tsx` | Vista única limpa com pré-visualização, origem, pseudónimo, análise de IA, selo de integridade Ed25519, incoerências, percurso cronológico e separadores de parecer (`Aprovar`, `Devolver`, `Rejeitar`). | RF-18, RF-19, RF-20, RI-01, RI-02, RNF-02, RNF-13 |
| `pages/EdicaoPage.tsx` | Estúdio de edição com recorte Pillow por coordenadas, ajuste visual, conversão, envio de derivado e atualização de metadados. | RF-14, UC-04 |
| `pages/PecasPage.tsx` | Gestão de peças, participantes, associação de conteúdos, publicação condicionada com erro explícito e ligação direta ao portal público. | RF-23, RF-31, UC-07 |
| `pages/PecasAfetadasPage.tsx` | Acionamento de invalidação, tabela de derivados por nível, lista de peças afetadas e tempo medido da consulta. | RF-24, RF-25, RNF-01, RI-05 |
| `pages/ResumoPublicoPage.tsx` | Portal público autónomo sem barra interna nem autenticação, WCAG 2.1 AA, linguagem simples e estados de conteúdo retirado ou não verificado. | RF-29, RF-30, RI-04, RD-06, RNF-14, RL-04 |
| `pages/AdminPage.tsx` | Painel em 3 separadores (`Utilizadores`, `Configurações`, `Auditoria`) sem acesso a conteúdos de fontes. | RF-31, RF-32, RF-33, RNF-08, RNF-09, RNF-16 |

---

## Parte 2: Matriz de Rastreabilidade Bidirecional (Requisito para Origem e Implementação)

### 2.1 Requisitos Implementados no Protótipo

| Requisito | Origem (RNG e RU) | UCs e RNFs | Estado | Tabelas BD | Módulos e Endpoints Backend | Páginas e Componentes Frontend | Testes Automatizados |
|---|---|---|---|---|---|---|---|
| **RF-31** Autenticação e menor privilégio | RNG-08, RNG-11; RU-03, RU-12 | UC-14, UC-11, RNF-06 a RNF-09 | Verificado | `utilizadores`, `sessoes`, `peca_participantes`, `auditoria` | `domain/auth.py`, `domain/rbac.py`, `routers/auth.py`, `routers/admin.py`, `routers/conteudos.py`, `routers/pecas.py` | `AuthContext.tsx`, `LoginPage.tsx`, `Layout.tsx`, `AdminPage.tsx` | `test_rf31_auth_rbac.py` (7), `test_rf23_pecas_publicacao.py` |
| **RF-01** Submeter conteúdo | RNG-01, RNG-03, RNG-05; RU-01, RU-15 | UC-01, RF-02 a RF-04, RD-01, RD-09, RNF-06 | Verificado | `conteudos`, `operacoes`, `configuracoes_sistema` | `domain/storage.py`, `domain/crypto.py`, `domain/chain.py`, `domain/state_machine.py`, `services/submissao_service.py`, `POST /api/conteudos` | `SubmeterPage.tsx`, `ConteudosPage.tsx` | `test_rf01_submissao.py` (6) |
| **RF-09** Pseudónimo estável da fonte | RNG-08, RNG-11; RU-03 | UC-01 (A2), RNF-05, RD-03, RL-03 | Verificado | `fontes`, `conteudos` | `services/fontes_service.py`, `services/submissao_service.py`, `GET/POST /api/fontes` | `SubmeterPage.tsx`, `VerificacaoPage.tsx` | `test_rf09_fontes_privacidade.py` (3) |
| **RF-10** Análise de IA e marca Suspeito | RNG-05, RNG-09; RU-06 | UC-03, RF-12, RF-13, RI-07, RD-04, RNF-03, RNF-16 | Verificado | `analises_ia`, `conteudos`, `configuracoes_sistema` | `domain/ai/*`, `services/submissao_service.py`, `POST /api/conteudos/{id}/reanalisar` | `Badges.tsx`, `SubmeterPage.tsx`, `VerificacaoPage.tsx`, `AdminPage.tsx` | `test_rf10_analise_ia.py` (4) e smoke HF CPU |
| **RF-18** Apresentar origem e registar parecer | RNG-03, RNG-04, RNG-05; RU-06 | UC-05, UC-06, RF-20, RF-21, RI-01, RI-02, RNF-02, RNF-13 | Verificado (técnico); pendente usabilidade presencial | `conteudos`, `operacoes`, `analises_ia`, `incoerencias`, `fontes` | `services/verificacao_service.py`, `domain/incoerencias.py`, `POST /abrir-verificacao`, `GET /verificacao`, `POST /parecer`, `POST /reenviar` | `VerificacaoPage.tsx`, `Badges.tsx`, `ConteudosPage.tsx` | `test_rf18_verificacao.py` (3), `test_rnf_desempenho_seguranca.py`, `gic_fluxos.test.tsx` |
| **RF-14** Registar operação e criar derivados | RNG-01, RNG-02, RNG-03; RU-05 | UC-04, RF-15, RD-02, RD-05 | Verificado | `conteudos`, `operacoes`, `derivacoes`, `incoerencias` | `services/edicao_service.py`, `domain/state_machine.py`, `POST /api/conteudos/{id}/operacoes` | `EdicaoPage.tsx`, `ConteudosPage.tsx` | `test_rf14_edicao_derivados.py` (3) |
| **RF-23** Associar a peça e publicar | RNG-01, RNG-06; RU-08 | UC-07 | Verificado | `pecas`, `peca_conteudos`, `peca_participantes`, `resumos_publicos`, `conteudos` | `services/pecas_service.py`, `routers/pecas.py` | `PecasPage.tsx` | `test_rf23_pecas_publicacao.py` (2) |
| **RF-29** Resumo público de origem | RNG-05, RNG-06, RNG-08; RU-03, RU-11 | UC-10, RF-30, RI-04, RD-06, RNF-14, RL-04 | Verificado (técnico); pendente usabilidade presencial | `resumos_publicos`, `conteudos`, `pecas` | `services/pecas_service.py`, `schemas/peca.py`, `routers/publico.py` | `ResumoPublicoPage.tsx` | `test_rf29_resumo_publico.py` (2), `gic_fluxos.test.tsx` |
| **RF-24** Invalidar, bloquear e propagar | RNG-02, RNG-09; RU-09 | UC-08, RI-05, RF-26 | Verificado | `conteudos`, `operacoes`, `auditoria`, `notificacoes` | `services/invalidacao_service.py`, `POST /api/conteudos/{id}/invalidar`, `GET /ficheiro` | `ModalInvalidacao.tsx`, `PecasAfetadasPage.tsx`, `VerificacaoPage.tsx` | `test_rf24_invalidacao_bloqueio.py`, `test_state_machine.py`, `gic_fluxos.test.tsx` |
| **RF-25** Identificar peças afetadas | RNG-02; RU-10 | UC-09, RD-05, RNF-01 | Verificado | `derivacoes`, `peca_conteudos`, `pecas`, `conteudos`, `utilizadores` | `services/invalidacao_service.py` (`WITH RECURSIVE`), `GET /api/conteudos/{id}/pecas-afetadas` | `PecasAfetadasPage.tsx` | `test_rf25_pecas_afetadas_ciclos.py` (2), `test_rnf_desempenho_seguranca.py` |
| **RF-16** *(extra)* Cadeia assinada Ed25519 | RNG-03; RU-07 | UC-04, UC-06, RNF-10, RD-02 | Verificado | `operacoes` | `domain/crypto.py`, `domain/chain.py` | `VerificacaoPage.tsx` | `test_rf18_verificacao.py`, `test_rf01_submissao.py` |
| **RF-19** *(extra)* Deteção de incoerências | RNG-03, RNG-04; RU-06 | UC-06, RF-20, RNF-16 | Verificado | `incoerencias`, `configuracoes_sistema` | `domain/incoerencias.py`, `services/edicao_service.py` | `VerificacaoPage.tsx` | `test_rf18_verificacao.py`, `test_rf14_edicao_derivados.py` |
| **RF-33** *(extra)* Trilha de auditoria | RNG-03, RNG-08, RNG-11; RU-07, RU-12 | UC-05, UC-11, RNF-08 | Verificado | `auditoria` | `domain/auth.py`, `domain/rbac.py`, `GET /api/admin/auditoria` | `AdminPage.tsx` | `test_rf31_auth_rbac.py`, `test_rf09_fontes_privacidade.py`, `test_rf01_submissao.py` |
| **RF-26** *(extra)* Notificações peças afetadas | RNG-02; RU-10 | UC-08 | Verificado | `notificacoes` | `services/invalidacao_service.py`, `routers/notificacoes.py` | `ConteudosPage.tsx` | `test_rf24_invalidacao_bloqueio.py` |
| **RF-02, RF-03, RF-04, RF-07, RF-08, RF-12, RF-13, RF-15, RF-20, RF-21, RF-22, RF-30, RF-32** *(apoio)* | RNG-01, RNG-03 a RNG-06, RNG-08, RNG-09, RNG-11; RU-01, RU-02, RU-05, RU-06, RU-11, RU-12 | UC-01 a UC-06, UC-10, UC-11 | Verificado | Tabelas acima correspondentes | Serviços e routers acima correspondentes | Vistas correspondentes | Suites `test_rf01_*`, `test_rf10_*`, `test_rf14_*`, `test_rf18_*`, `test_rf29_*`, `test_rf31_*` |

### 2.2 Requisitos Adiados ou Fora do Âmbito do Protótipo

| Requisito | Origem (RNG e RU) | Prioridade (2.ª Entrega) | Estado no Protótipo | Justificação e Base Preparada |
|---|---|---|---|---|
| **RF-05** Áudio e texto | RNG-01; RU-01 | Could | Parcial (modelo de dados) | Enumeração `TipoMedia` inclui `audio` e `texto`; a interface e análise IA priorizam imagem e vídeo conforme decisão `PE-4`. |
| **RF-06** Captação sem rede | RNG-01; RU-01 | Won't | Adiado | Explicitamente excluído do ciclo do protótipo; a data e o local de captação já são preservados na submissão diferida. |
| **RF-11** Desfoque automático de rostos e cofre | RNG-10, RNG-11; RU-04 | Should | Parcial (cofre cifrado) | Cofre cifrado `/storage/cofre` (`RD-07`, `RNF-06`) e campo `conteudo_sensivel` implementados; desfoque automático de rostos adiado para iteração seguinte (depende de política jurídica `PE-3`). |
| **RF-17 e RF-27** Registo corretivo e reabertura | RNG-03; RU-05, RU-09 | Could | Parcial (domínio) | Transição `Bloqueado -> Em verificação` (`REABRIR`) e tipo `reabertura` suportados na máquina de estados e testados em `test_state_machine.py`; fluxo dedicado na UI fica para iteração seguinte. |
| **RF-28** Aviso em vez de bloqueio | RNG-09; RU-09 | Could | Adiado | A política por omissão bloqueia o ficheiro (`RF-24`); o modo apenas aviso depende de política editorial. |
| **RF-34** Reutilização de arquivo com derivação | RNG-03; RU-13 | Could | Parcial (consulta) | Perfil `arquivo` consulta conteúdos publicados e arquivados sem reutilizar bloqueados; fluxo dedicado de republicação de arquivo adiado. |
| **RF-35** Painel de indicadores para direção | RNG-07, RNG-02, RNG-04; RU-14 | Should | Implementado | Perfil `direcao` consulta apenas indicadores agregados por período (`/api/direcao/indicadores`): submissões, publicações, cobertura de origem e tempos médios; acesso restrito por RBAC. |
| **RF-36** Exportação normalizada C2PA | RNG-06; RU-15 | Won't | Adiado | Explicitamente fora de âmbito neste ciclo. |

**Verificação de completude e ausência de órfãos:** Todos os 10 requisitos prioritários selecionados na 2.ª entrega estão integralmente implementados e cobertos por testes automatizados, com rastreabilidade para trás até `RNG-01`..`RNG-11` e `RU-01`..`RU-15`. Todos os módulos e funcionalidades adicionais implementados (`RF-16`, `RF-19`, `RF-33`, `RF-26`, `RF-32` e requisitos de apoio) respondem diretamente a requisitos especificados na 2.ª entrega, resultando em **zero requisitos órfãos** e **zero código órfão**.

---

## Parte 3: Rastreabilidade Arquitetural dos Requisitos Não Funcionais

Ao contrário dos requisitos funcionais, que tendem a mapear-se para endpoints e páginas específicas, os requisitos não funcionais condicionam decisões transversais de arquitetura, estruturas de dados, middleware, segurança e desenho de interface.

### 3.1 Atributos de Qualidade Externos (Observáveis em Utilização e Operação)

| RNF | Categoria | Concretização Arquitetural e Mecanismos Transversais | Verificação e Estado |
|---|---|---|---|
| **RNF-01** (< 60 s peças afetadas) | Desempenho | Índices em `derivacoes(origem_id, derivado_id)` e `peca_conteudos(conteudo_id)`; consulta PostgreSQL `WITH RECURSIVE` com vetor `caminho` para cortar ciclos na própria BD em ida única. | Verificado (`test_rf25_*` e `test_rnf_desempenho_seguranca.py`: < 100 ms em 25 níveis). |
| **RNF-02** (< 5 s vista de verificação) | Desempenho | Endpoint consolidado `GET /verificacao` (uma única viagem HTTP), validação criptográfica Ed25519 em memória e chaves estrangeiras indexadas em `operacoes(conteudo_id)`. | Verificado (`test_rnf_desempenho_seguranca.py`: < 200 ms para 50 registos). |
| **RNF-03** (< 30 s imagem / < 5 min vídeo) | Desempenho | Modelo compacto `SiglipForImageClassification` em cache local (`HF_HOME`), inferência CPU sem rede e amostragem de 5 frames uniformes via FFmpeg/OpenCV. | Verificado em CPU local (422 ms imagem; 2 658 ms vídeo MP4). |
| **RNF-05** (zero identidade real da fonte) | Privacidade | Separação física em tabela `fontes` sem qualquer coluna de identidade, validação Pydantic `extra="forbid"`, allowlist estrita no resumo público e ausência de dados de fonte em logs/auditoria. | Verificado (`test_rf09_fontes_privacidade.py` com varrimento completo de BD, auditoria e logs). |
| **RNF-06** (TLS 1.2+, hash adaptativo, cofre) | Segurança | `infra/nginx/tls.conf` com `TLSv1.2 TLSv1.3`, hashing de palavras-passe em `Argon2` (`argon2-cffi`), cifra simétrica `Fernet` em `/storage/cofre` com chave por variável de ambiente. | Verificado em testes automatizados (`test_rf31_*`, `test_rf01_*`) e revisão da configuração Nginx TLS. |
| **RNF-07** (5 falhas e 30 min inatividade) | Segurança | Contadores `tentativas_falhadas` e `bloqueado_ate` na tabela `utilizadores`; tabela `sessoes` validada a cada pedido autenticado no servidor com renovação de `ultima_atividade_em`. | Verificado (`test_rf31_auth_rbac.py`). |
| **RNF-08** (permissões no servidor + auditoria) | Segurança | Dependências FastAPI centralizadas em `domain/rbac.py` aplicadas em todos os routers internos; qualquer recusa grava evento `acesso_recusado` na tabela `auditoria`. | Verificado (`test_rf31_auth_rbac.py` e passo 7 E2E). |
| **RNF-09** (minimização RGPD e pseudonimização) | Conformidade | Referências da cadeia `operacoes` por UUID interno; ação administrativa substitui nome e e-mail por valores pseudonimizados mantendo 100 % das assinaturas Ed25519 válidas. | Verificado (`test_rf31_auth_rbac.py`); política formal de prazos de retenção permanece em `QA-4`. |
| **RNF-10** (100 % deteção de adulteração) | Integridade | Cadeia append-only com `hash_anterior`, resumo SHA-256 canónico e assinatura digital Ed25519 verificada automaticamente na abertura para verificação. | Verificado (`test_rf18_verificacao.py`). |
| **RNF-11** (fiabilidade perante falha de IA) | Fiabilidade | Persistência atómica do conteúdo em `Recebido` antes de invocar o modelo de IA; exceções do detetor movem para `Análise pendente` com repetição. | Verificado (`test_rf01_submissao.py`, `test_rf10_analise_ia.py`); cópia de segurança diária operacional aplicável em produção. |
| **RNF-13** (verificação ≤ 5 min sem formação) | Usabilidade | Consolidação numa única página (`VerificacaoPage.tsx`), hierarquia visual limpa, sem jargão técnico nem códigos internos, ações de parecer agrupadas em separadores claros. | Implementado; protocolo pronto em `docs/teste_usabilidade.md`, sessão presencial com 5 utilizadores pendente. |
| **RNF-14** (resumo público simples WCAG 2.1 AA) | Usabilidade | Página pública dedicada sem chrome administrativo, alto contraste, foco visível por teclado, skip-link, atributos semânticos ARIA e textos claros em português de Portugal. | Verificado a nível técnico (`gic_fluxos.test.tsx`); validação com 5 leitores pendente de sessão presencial. |
| **RNF-15 e RNF-17** (≥ 360 px e PT-PT) | Compatibilidade e Localização | CSS responsivo com grelhas fluidas, cartões adaptáveis para ecrãs móveis a partir de 360 px e toda a interface, validações e mensagens de erro redigidas em português de Portugal. | Verificado em `eslint`, `vitest`, build e inspeção de textos. |

### 3.2 Atributos de Qualidade Internos (Manutenção, Evolução e Instalação)

| Requisito | Categoria | Concretização Arquitetural | Verificação e Estado |
|---|---|---|---|
| **RNF-16** (parâmetros configuráveis sem código) | Configurabilidade | Tabela `configuracoes_sistema` lida dinamicamente por `domain/config_service.py` e editável via `AdminPage.tsx` e `/api/admin/configuracoes`. | Verificado (`test_rf10_analise_ia.py`, `AdminPage.tsx`). |
| **RI-07** (isolamento do modelo de IA) | Modularidade | Classe abstrata `DetetorIA` desacopla totalmente os serviços de domínio da implementação concreta (`DetetorHuggingFace` ou `DetetorFake`), trocável por configuração. | Verificado (`test_rf10_analise_ia.py`). |
| **RI-08** (contrato OpenAPI único) | Interoperabilidade | FastAPI gera esquema OpenAPI em `/docs` e `/openapi.json`; o frontend acede aos dados exclusivamente através de `frontend/src/api/client.ts`. | Verificado (`scripts/verificar_demo_live.py`). |
| **RNF-18 e RP-02** (instalação com comando único) | Instalabilidade | `docker-compose.yml`, Dockerfiles multi-stage e `entrypoint.sh` idempotente (migrações + seed), acompanhados de instruções detalhadas em `README.md`. | Ficheiros completos e revistos; execução final em máquina com Docker Engine pendente (posto de desenvolvimento sem Docker/WSL). |

---

## Parte 4: Mapa de Navegação e Diálogo das Interfaces

O diagrama seguinte representa todos os ecrãs da aplicação web (`frontend/src/App.tsx`), os fluxos válidos entre vistas e as condições de acesso ou ação associadas a cada transição.

```mermaid
flowchart TD
    PUB["/publico (Índice Público sem conta)"]
    PUB_C["/publico/conteudos/:id (Resumo Público de Conteúdo)"]
    PUB_P["/publico/pecas/:id (Resumo Público de Peça)"]
    LOGIN["/login (Autenticação Interna)"]
    PAINEL["/ (Painel de Conteúdos)"]
    SUB["/submeter (Submissão e Fonte Anónima)"]
    VER["/conteudos/:id/verificar (Vista Única de Verificação)"]
    EDIT["/conteudos/:id/editar (Edição e Derivação)"]
    PECAS["/pecas (Peças e Publicação)"]
    AFET["/conteudos/:id/afetadas (Invalidação e Peças Afetadas)"]
    MODAL["Modal de Confirmação de Bloqueio (RI-05)"]
    ADMIN["/admin (Utilizadores, Configurações e Auditoria)"]

    PUB -->|"Abrir peça publicada"| PUB_P
    PUB_P -->|"Abrir resumo de conteúdo"| PUB_C
    LOGIN -->|"Aceder ao portal público"| PUB
    LOGIN -->|"Login válido (perfis operacionais)"| PAINEL
    LOGIN -->|"Login válido (administrador)"| ADMIN

    PAINEL -->|"Submeter (fornecedor)"| SUB
    SUB -->|"Submissão concluída"| PAINEL
    PAINEL -->|"Verificar (verificador)"| VER
    PAINEL -->|"Editar (editor_imagem, Aprovado)"| EDIT
    PAINEL -->|"Peças (perfis com acesso)"| PECAS
    PAINEL -->|"Impacto / Invalidar (verificador ou editor_responsavel)"| AFET

    VER -->|"Parecer registado"| PAINEL
    VER -->|"Abrir bloqueio"| MODAL
    AFET -->|"Abrir bloqueio"| MODAL
    MODAL -->|"Motivo + confirmação marcada"| AFET

    EDIT -->|"Operação registada"| PAINEL
    PECAS -->|"Abrir página pública (peça publicada)"| PUB_P

    PAINEL -->|"Terminar sessão"| LOGIN
    ADMIN -->|"Terminar sessão"| LOGIN
```

### Tabela de Transições e Guardas de Diálogo

| Origem | Destino | Condição / Guarda | Comportamento Esperado |
|---|---|---|---|
| Qualquer rota interna | `/login` | Utilizador sem sessão válida ou sessão expirada (> 30 min) | Redireciona para `/login` sem expor dados internos. |
| `/login` | `/` | Credenciais válidas (perfis não administradores) | Inicia sessão e abre o painel filtrado segundo o menor privilégio. |
| `/login` | `/admin` | Credenciais válidas (`administrador`) | Redireciona diretamente para administração (sem acesso a conteúdos de fontes). |
| `/` | `/submeter` | Perfil `fornecedor` | Abre formulário de envio de ficheiro, declaração de origem e seleção/criação de fonte confidencial. |
| `/` | `/conteudos/:id/verificar` | Perfil `verificador` | Regista abertura de verificação, valida integridade Ed25519 e apresenta todos os dados numa só página. |
| `/` | `/conteudos/:id/editar` | Perfil `editor_imagem` e conteúdo `Aprovado` | Permite recorte Pillow, ajuste, conversão, envio de derivado ou atualização de metadados. |
| `/conteudos/:id/verificar` ou `/conteudos/:id/afetadas` | `ModalInvalidacao` | Perfil `verificador` ou `editor_responsavel` e conteúdo não `Bloqueado` | Mantém botão de confirmação inativo até preencher motivo e assinalar confirmação explícita (`RI-05`). |
| `/pecas` | `/publico/pecas/:id` | Peça no estado `Publicada` | Abre ligação pública direta sem exigir sessão nem mostrar navegação interna (`RI-04`). |
| Qualquer origem externa | `/publico`, `/publico/conteudos/:id`, `/publico/pecas/:id` | Sem pré-condição de autenticação | Mostra resumo verificado, aviso de origem não verificada ou aviso de conteúdo retirado (`RF-29`, `RF-30`). |
