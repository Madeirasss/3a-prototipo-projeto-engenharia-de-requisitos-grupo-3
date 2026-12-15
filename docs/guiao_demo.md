# Guião de apresentação (10 minutos) e defesa (5 minutos): Protótipo GIC

**Sistema:** GIC, Sistema de Gestão e Integridade de Conteúdos Digitais (Grupo 3, LEI, Universidade da Madeira)  
**Formato da avaliação:** 10 minutos de apresentação + 5 minutos de perguntas/defesa (15/12, 9h-11h, anf. 3, ou 16/12, 14h-16h, sala 30, conforme horário do grupo).  
**Critérios de avaliação da apresentação:** Explicação geral do problema (**20 %**), explicação da elicitação (**20 %**), lista dos requisitos prioritários (**20 %**) e demonstração do protótipo (**40 %**).

---

## Preparação prévia (antes de entrar na sala)

1. Arrancar a aplicação (com base de dados já povoada pelo seed idempotente `backend/app/seed.py`):
   - **Docker:** `docker compose up --build` (portal em `http://localhost:3000`, portal público em `http://localhost:3000/publico`, OpenAPI em `http://localhost:8000/docs`).
   - **Local (3 terminais PowerShell):** PostgreSQL na porta `5433`, backend com `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000` (com `AUTO_SEED=true` ativo por omissão) e frontend em `http://localhost:5173`.
2. Garantir que a base de dados está no estado limpo de demonstração (cadeia de 3 níveis do *Porto do Funchal* publicada e pronta para invalidar no minuto 8).
3. Ter aberta no browser a página `/login` e uma imagem sintética `.jpg` ou `.png` na pasta de trabalho para submeter ao vivo.
4. **Palavra-passe comum das contas de demonstração:** `GicDemo2026!`

---

## Estrutura dos 10 minutos de apresentação (20 % + 20 % + 20 % + 40 %)

### 1. Explicação geral do problema (Minuto 0:00 a 2:00, 20 %)

- **Contexto da redação:** Numa redação jornalística circulam centenas de imagens e vídeos por dia entre repórteres, colaboradores externos, editores, verificadores de factos e leitores.
- **Riscos reais sem rastreabilidade:**
  - Quando uma imagem suspeita ou gerada por IA entra na redação, é difícil reconstituir a origem sem recorrer a e-mails ou memória das pessoas.
  - Se um conteúdo falso já foi publicado e recortado em várias versões, identificar todas as peças afetadas pode demorar demasiado tempo (`RNG-02`: meta de resposta inferior a 30 minutos).
  - Fontes confidenciais e pessoas em risco (como menores) exigem proteção permanente de identidade e localização exata (`RNG-08`, `RNG-11`).
  - Leitores precisam de confirmar a proveniência do que leem sem criar conta nem aceder a dados privados da redação (`RNG-06`).
- **Propósito do protótipo GIC:** Protótipo evolutivo vertical (React/TypeScript, FastAPI, PostgreSQL com consultas recursivas `WITH RECURSIVE`, IA local em CPU e cadeia assinada Ed25519) que resolve estes fluxos críticos de ponta a ponta.

### 2. Explicação da elicitação (Minuto 2:00 a 4:00, 20 %)

- **Evolução entre a 1.ª e a 2.ª entregas:** A 1.ª entrega apoiou-se sobretudo no enunciado e nas respostas iniciais do cliente. Na 2.ª entrega o trabalho foi alargado a **sete tipos de fonte (`F1` a `F7`)** registados em diário de bordo:
  - **Fontes primárias:** Entrevista presencial estruturada com o cliente Prof. Pedro Andrade (`F1`, respostas `RC1` a `RC7` e pontos por esclarecer `PE-1` a `PE-4`) e análise documental do enunciado (`F2`).
  - **Fontes secundárias:** Legislação RGPD, proteção de fontes/menores e Regulamento (UE) 2024/1689 (`F3`), benchmark de soluções/C2PA (`F4`), seis cenários de utilização extremos `CEN-1` a `CEN-6` (`F5`), normas ISO/IEC 25010 e ISO/IEC/IEEE 29148 (`F6`) e revisão cruzada por pares com registo de 8 defeitos `D-01` a `D-08` (`F7`).
- **Exemplos concretos de decisões saídas da elicitação:**
  - `RC5` e `CEN-5` originaram o pseudónimo estável sem coluna de identidade (`RF-09`, `RNF-05`).
  - `PE-2` e `RC4` definiram que a IA apenas sinaliza `Suspeito`, exigindo decisão humana antes de bloquear (`RF-13`).
  - `CEN-1` (falso descoberto após publicação) e `CEN-6` (cadeia de edições) originaram o bloqueio com propagação e a consulta recursiva anti-ciclos em menos de 60 segundos (`RF-24`, `RF-25`, `RNF-01`).

### 3. Requisitos prioritários e critérios essenciais (Minuto 4:00 a 6:00, 20 %)

Apresentar os **10 requisitos funcionais prioritários** (pontuação >= 4,30 numa matriz ponderada de Valor, Cliente, Risco, Facilidade e Dependências, todos com dependências fechadas dentro do conjunto) e os **requisitos não funcionais Must** associados:

| Ordem por dependência | Requisito prioritário | Critério essencial de aceitação |
|---|---|---|
| `RF-31` (4,70) | Autenticação e menor privilégio | Sem sessão não abre nada interno; jornalista vê só os seus conteúdos e peças em que participa; recusas 403 auditadas (`RNF-06`, `RNF-08`). |
| `RF-01` (4,70) | Submeter conteúdo e 1.º registo | Devolve UUID, grava em `Recebido` antes da IA, calcula SHA-256 exato e assina o 1.º registo (`RF-16`). |
| `RF-09` (4,50) | Pseudónimo estável da fonte | Mesmo pseudónimo `Fonte-XXXX` em vários envios; zero colunas ou registos de identidade real (`RNF-05`). |
| `RF-10` (4,30) | Análise local por IA e `Suspeito` | Inferência 100 % local em CPU (`Ateeqq/ai-vs-human-image-detector`), marca `Suspeito` acima do limiar sem bloqueio automático (`RF-13`). |
| `RF-18` (4,45) | Vista única de verificação e parecer | Origem, pseudónimo, IA, integridade Ed25519 (`RNF-10`), incoerências (`RF-19`) e parecer numa página em < 5 s (`RNF-02`). |
| `RF-14` (4,70) | Edição e criação de derivados | Recorte/ajuste/conversão/upload cria derivado ligado ao original em `Pendente de verificação` com hash antes/depois. |
| `RF-23` (4,45) | Associar a peça e publicar | Bloqueia publicação indicando exatamente qual conteúdo impede; publica apenas se todos estiverem `Aprovado` e não `Bloqueado`. |
| `RF-29` (4,55) | Resumo público sem conta | Abre por ligação direta sem login, inclui indicação de IA (herdada em derivados) e oculta pseudónimos e localização exata. |
| `RF-24` (4,60) | Invalidar, bloquear e propagar | Exige motivo e confirmação explícita (`RI-05`), bloqueia descarga, propaga `Suspeito` aos derivados e notifica responsáveis (`RF-26`). |
| `RF-25` (4,50) | Identificar peças afetadas | Lista derivados e peças afetadas em < 60 s (`RNF-01`) via `WITH RECURSIVE`, mesmo com ciclos `A -> B -> C -> A`. |

### 4. Demonstração ao vivo do protótipo (Minuto 6:00 a 10:00, 40 %)

Como o protótipo arranca com dados pré-carregados coerentes em todas as vistas, a demonstração de 4 minutos percorre o ciclo completo sem perder tempo a criar dados de raiz:

1. **Minuto 6:00 a 7:00 | Submissão, pseudónimo e IA local (`RF-01`, `RF-09`, `RF-10`, `RF-31`):**
   - Login rápido como `jornalista1@gic.pt` (Ana Silva). Mostrar a notificação do item devolvido (`RF-21`) e que o envio privado de `jornalista2@gic.pt` não aparece (`RF-31`).
   - Em `/submeter`, carregar uma imagem sintética associada a `Fonte-7F3A` (destacando que não existe campo de nome real da fonte). Mostrar o UUID, o hash SHA-256 e o resultado real do modelo local em CPU.
2. **Minuto 7:00 a 8:00 | Vista única de verificação, Edição e Publicação condicionada (`RF-18`, `RF-14`, `RF-23`):**
   - Entrar como `verificador@gic.pt` (Diogo Pereira), abrir o conteúdo submetido (ou o item pré-semeado *«Ilustração enviada como fotografia (Suspeita de IA)»*), mostrar numa só página o selo **Cadeia íntegra (Ed25519)**, o pseudónimo `Fonte-7F3A`, a análise de IA e a justificação obrigatória em conteúdos `Suspeito`, e aprovar o conteúdo acabado de submeter.
   - Entrar rapidamente como `editor.imagem@gic.pt` (Carla Mendes), fazer um recorte Pillow no servidor gerando um derivado em `Pendente de verificação`.
   - Entrar como `editor.resp@gic.pt` (Eva Martins) em `/pecas`, associar o derivado ainda pendente a uma peça e clicar em **Autorizar publicação** para mostrar a recusa explícita com o ID e estado do derivado (`RF-23`).
3. **Minuto 8:00 a 9:00 | Portal público sem login (`RF-29`, `RF-30`):**
   - Abrir `/publico` e entrar numa peça já publicada (*«Peça 1: Reportagem Porto do Funchal (Original)»*). Mostrar a origem geral, operações, indicação de IA e organização responsável sem login, sem `Fonte-*` e sem coordenadas exatas.
4. **Minuto 9:00 a 10:00 | Invalidação, peças afetadas em < 60 s, ciclo e auditoria (`RF-24`, `RF-25`, `RF-33`):**
   - Como `editor.resp@gic.pt`, abrir **Impacto e bloqueio** de *«Fotografia aérea sintética: Porto do Funchal»* (3 níveis, 5 peças).
   - Clicar em **Invalidar e bloquear**, mostrar o modal `RI-05` (botão desativado até preencher motivo e confirmar), confirmar e mostrar: estado `Bloqueado`, 3 derivados `Suspeito`, 5 peças afetadas listadas em poucos milissegundos (`< 60 000 ms`) e estado `Conteúdo retirado` no resumo público.
   - Abrir o impacto de *«Cenário de ciclo deliberado: Nó A»* para mostrar o corte de ciclo `A -> B -> C -> A` sem repetições.
   - Terminar em `admin@gic.pt` (`/admin`) mostrando a gestão de perfis/pseudonimização RGPD, o limiar de IA configurável (`RNF-16`) e a trilha de auditoria (`RF-33`).

---

## Preparação para os 5 minutos de perguntas e defesa

- **«Porque usam pseudónimo estável em vez de guardar o nome da fonte cifrado?»**  
  Por decisão de privacidade desde a conceção (`RF-09`, `RNF-05`, `RD-03`), a tabela `fontes` não tem coluna para identidade real, reduzindo a zero o risco de fuga interna ou por cópia de segurança enquanto preserva histórico de credibilidade por pseudónimo.
- **«E se o modelo de IA errar (falso positivo ou falso negativo)?»**  
  A IA nunca bloqueia sozinha (`RF-13`). Marca apenas `Suspeito` acima de um limiar configurável em `/admin` (`RNF-16`), gera aviso de divergência quando contradiz a declaração e obriga o verificador a justificar a aprovação. Além disso, a interface `DetetorIA` (`RI-07`) permite trocar de modelo por configuração.
- **«Como garantem que um recorte de imagem de IA não esconde a origem no resumo público?»**  
  Ao gerar o resumo público de um derivado sem análise própria, o serviço percorre os antecessores recursivamente e herda a indicação de IA mais severa (`PUB-02`, validado em `test_rf29_derivado_herda_indicacao_ia_da_origem_no_resumo_publico`).
- **«Como garantem < 60 s mesmo com derivações circulares?»**  
  A consulta `WITH RECURSIVE` em PostgreSQL mantém um vetor `caminho` (`WHERE NOT (d.derivado_id = ANY(a.caminho))`), travando ciclos na própria base de dados e respondendo em milissegundos (validado em 25 níveis e no ciclo deliberado `A -> B -> C -> A`).
- **«Ficou algum requisito por validar fora dos testes automatizados?»**  
  Sim, assumido com transparência: a verificação de arranque em contentores (`RNF-18`, ficheiros Docker completos) numa máquina com Docker Engine ativo e a sessão presencial de usabilidade com 5 utilizadores (`RNF-13`, `RNF-14`, protocolo pronto em `docs/teste_usabilidade.md`).

---

## Apêndice: Roteiro completo de referência (7 passos E2E)

Para consultas detalhadas durante a defesa ou verificação manual passo a passo:
1. **Passo 1 (`RF-01`, `RF-09`, `RF-10`):** `jornalista1@gic.pt` submete em `/submeter` -> `Recebido` -> análise local Hugging Face CPU -> `Pendente de verificação`.
2. **Passo 2 (`RF-18`, `RF-16`, `RF-19`, `RF-20`):** `verificador@gic.pt` abre `/conteudos/:id/verificar` -> valida Ed25519 e incoerências -> aprova (com justificação se `Suspeito`).
3. **Passo 3 (`RF-14`):** `editor.imagem@gic.pt` edita conteúdo `Aprovado` em `/conteudos/:id/editar` -> cria derivado em `Pendente de verificação`.
4. **Passo 4 (`RF-23`):** `editor.resp@gic.pt` cria/gere peça em `/pecas` -> publicação recusada com ID do pendente -> após aprovação do derivado, publica e gera snapshots públicos.
5. **Passo 5 (`RF-29`, `RF-30`):** Leitor acede a `/publico/pecas/:id` ou `/publico/conteudos/:id` sem sessão; vê resumo simples e sem identidades nem morada exata.
6. **Passo 6 (`RF-24`, `RF-25`, `RF-26`):** `editor.resp@gic.pt` ou `verificador@gic.pt` invalida em `/conteudos/:id/afetadas` com motivo e confirmação (`RI-05`) -> bloqueio imediato, propagação `Suspeito`, notificações e lista de peças afetadas em `< 60 s`.
7. **Passo 7 (`RF-31`, `RF-32`, `RF-33`):** Tentativa fora de escopo devolve HTTP 403 auditado; `admin@gic.pt` gere utilizadores, pseudonimização RGPD, parâmetros (`RNF-16`) e auditoria sem aceder a conteúdos.
