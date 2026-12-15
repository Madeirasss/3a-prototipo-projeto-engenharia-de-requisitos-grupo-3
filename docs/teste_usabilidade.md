# Protocolo de Teste de Usabilidade: Verificação (RNF-13) e Consulta Pública (RNF-14)

**Sistema:** GIC, Sistema de Gestão e Integridade de Conteúdos Digitais (Grupo 3)  
**Requisitos validados:** `RF-18`, `RF-29`, `RNF-02` (carregamento < 5 s), `RNF-13` (verificação em 5 minutos ou menos por utilizador sem formação técnica), `RNF-14` (leitor compreende a origem sem ajuda, WCAG 2.1 nível AA), `RNF-15` (ecrãs a partir de 360 px), `RI-01`, `RI-02`, `RI-04`.

---

## 1. Objetivos do Teste

1. **Verificação rápida numa só vista (`RNF-13` e `RF-18`):** Confirmar que um utilizador sem formação técnica especializada, no papel de verificador de factos (`CEN-3`), consegue analisar a origem declarada, o pseudónimo da fonte, o resultado da análise de IA, a integridade do percurso e eventuais incoerências numa única página, registando o parecer em **5 minutos ou menos (≤ 300 segundos)** para um conteúdo sem incoerências.
2. **Clareza da consulta pública (`RNF-14` e `RF-29`):** Confirmar que um leitor comum, sem conta e sem formação prévia (`CEN-4`), consegue abrir a página pública de origem por ligação direta e responder corretamente de onde vem o conteúdo, se existe envolvimento de IA e qual a organização responsável.
3. **Legibilidade multidispositivo e acessibilidade (`RNF-15` e `RI-02`):** Confirmar conforto de leitura e navegação tanto em desktop como em ecrã móvel de 360 px de largura, garantindo que a distinção entre material captado, alterado por IA, gerado por IA e marcado como `Suspeito` nunca depende apenas da cor.
4. **Avaliação da navegação e deteção de pontos de atrito:** Observar se os utilizadores seguem o caminho esperado sem desvios, identificar hesitações e recolher comentários qualitativos para orientar melhorias em iterações seguintes.

---

## 2. Participantes e Preparação do Ambiente

- **Amostra e diversidade:** Pelo menos **5 participantes (`P1` a `P5`)** com níveis variados de experiência digital e sem formação técnica em segurança informática, criptografia ou engenharia de software (incluindo utilizadores com familiaridade informática reduzida e utilizadores habituados a portais web de notícias).
- **Dispositivos e navegadores (`RNF-15`):** Pelo menos 3 participantes em desktop (`1366 px` a `1920 px`) e pelo menos 2 participantes em ecrã móvel (`360 px` a `390 px`), utilizando as duas últimas versões estáveis de Chrome, Firefox, Edge ou Safari.
- **Ambiente de teste:** Aplicação GIC em execução com dados 100 % sintéticos carregados pelo script de seed (`RP-04`, sem fotografias reais de pessoas nem dados reais de fontes).
- **Medição de tempo:** Cronometrado desde o clique em **Verificar** na lista de conteúdos até à confirmação de **Parecer registado**.
- **Papéis da equipa durante cada sessão:**
  - **Facilitador:** Lê o enquadramento inicial e o enunciado de cada tarefa, mantendo uma postura neutra e evitando intervir (só auxilia se o participante ficar bloqueado por mais de 5 minutos).
  - **Observador:** Regista os tempos, se a navegação foi direta ou teve desvios, os momentos de hesitação ou confusão, os erros cometidos e os comentários feitos em voz alta (*think-aloud*).

---

## 3. Enquadramento Inicial a Ler ao Participante (Gestão de Expectativas)

Antes de começar a primeira tarefa, o facilitador lê o seguinte texto para alinhar expectativas sobre o protótipo:

> *"Vai experimentar um protótipo funcional evolutivo do sistema GIC. Todos os ficheiros, notícias e contas apresentados são dados de demonstração sintéticos criados apenas para este teste. Estamos a avaliar a clareza da interface e não o seu desempenho pessoal; não existem respostas certas ou erradas. Por se tratar de um protótipo a correr localmente sobre uma base de dados pequena, a velocidade de carregamento que vai observar é indicativa da experiência de interface e não representa diretamente o comportamento sob carga real de uma redação. Pedimos que pense em voz alta enquanto navega e que nos diga livremente sempre que algo lhe parecer confuso, incompleto ou desnecessário."*

---

## 4. Guião de Tarefas

### Tarefa T1: Verificação de conteúdo sem incoerências (Meta RNF-13: ≤ 5 minutos)
- **Contexto lido ao participante:** *"Imagine que integra a equipa de verificação de factos antes do fecho de edição. Acabou de chegar um vídeo de reportagem para validar. Abra o conteúdo «Vídeo sintético de demonstração: Reportagem de terreno», confirme o pseudónimo da fonte, a origem declarada, o resultado da análise de IA e a integridade do percurso registado. Se tudo estiver consistente, aprove o conteúdo."*
- **Conta de teste:** `verificador@gic.pt` / `GicDemo2026!`
- **Critério de sucesso:** O participante abre a vista única, identifica corretamente em voz alta a origem, o pseudónimo `Fonte-2E11`, a indicação de IA e a integridade da cadeia, e conclui o parecer no separador **Aprovar** em **≤ 300 segundos**, sem ajuda.

### Tarefa T2: Conteúdo assinalado como «Suspeito» pela IA (`RF-10`, `RF-13`, `RF-20`, `RI-02`)
- **Contexto lido ao participante:** *"Abra agora o conteúdo «Ilustração enviada como fotografia (Suspeita de IA)». Observe o destaque de Suspeito e a incoerência detetada entre a declaração e a análise de IA. Escolha se pretende devolver ao jornalista com pedido de esclarecimento ou rejeitar com motivo."*
- **Critério de sucesso:** O participante reconhece de imediato o alerta textual `SUSPEITO` (sem o confundir com um conteúdo bloqueado), identifica a divergência e regista o parecer no separador **Devolver** ou **Rejeitar** com motivo preenchido em **≤ 300 segundos**.

### Tarefa T3: Consulta pública pelo leitor sem conta (Meta RNF-14)
- **Contexto lido ao participante:** *"Recebeu a ligação direta para o portal público (`/publico`). Sem iniciar sessão, abra a peça publicada «Peça 1: Reportagem Porto do Funchal (Original)» e responda a quatro perguntas: (1) Qual a origem geral da imagem? (2) Foi gerada ou alterada por IA? (3) Qual é a organização responsável? (4) Consegue saber o nome da fonte ou a morada exata da captação?"*
- **Critério de sucesso:** O participante responde corretamente às quatro perguntas sem ajuda e confirma que nenhuma identidade nem localização exata fica visível.

---

## 5. Grelha de Registo de Tempos e Observações

| Participante | Perfil Digital e Dispositivo | T1 Tempo (s) | T1 ≤ 300 s | Navegação (Direta / Desvios) | Hesitações ou Confusão | Erros / Ajuda | T2 Tempo (s) | T2 Reconheceu `Suspeito` | T3 4/4 Corretas | Observações |
|---|---|---:|:---:|---|---|:---:|---:|:---:|:---:|---|
| **P1** | Utilizador geral, Desktop (1440 px) | `[ ] s` | `[ ] Sim / Não` | `[ ]` | `[ ]` | `[ ]` | `[ ] s` | `[ ] Sim / Não` | `[ ] Sim / Não` | |
| **P2** | Experiência reduzida, Desktop (1366 px) | `[ ] s` | `[ ] Sim / Não` | `[ ]` | `[ ]` | `[ ]` | `[ ] s` | `[ ] Sim / Não` | `[ ] Sim / Não` | |
| **P3** | Leitor frequente, Desktop (1920 px) | `[ ] s` | `[ ] Sim / Não` | `[ ]` | `[ ]` | `[ ]` | `[ ] s` | `[ ] Sim / Não` | `[ ] Sim / Não` | |
| **P4** | Utilizador geral, Telemóvel (360 px) | `[ ] s` | `[ ] Sim / Não` | `[ ]` | `[ ]` | `[ ]` | `[ ] s` | `[ ] Sim / Não` | `[ ] Sim / Não` | |
| **P5** | Experiência reduzida, Telemóvel (390 px) | `[ ] s` | `[ ] Sim / Não` | `[ ]` | `[ ]` | `[ ]` | `[ ] s` | `[ ] Sim / Não` | `[ ] Sim / Não` | |
| **Resumo** | 5 participantes (3 desktop, 2 móvel) | **`[ ] s`** | **`[ ] / 5`** | | | | **`[ ] s`** | **`[ ] / 5`** | **`[ ] / 5`** | |

---

## 6. Questionário Quantitativo Pós-Teste

Escala de 1 (Discordo totalmente) a 5 (Concordo totalmente):

| # | Afirmação | P1 | P2 | P3 | P4 | P5 | Média |
|---|---|---:|---:|---:|---:|---:|---:|
| Q1 | Consegui encontrar origem, fonte, análise de IA e percurso numa única página sem procurar noutros ecrãs (`RI-01`). | | | | | | |
| Q2 | A linguagem da interface é clara e compreensível sem formação técnica (`RNF-13`, `RNF-17`). | | | | | | |
| Q3 | A diferença entre conteúdo captado, alterado por IA, gerado por IA e `Suspeito` é clara apenas pelo texto (`RI-02`). | | | | | | |
| Q4 | Na página pública compreendi de onde vem o conteúdo sem precisar de criar conta nem pedir ajuda (`RNF-14`). | | | | | | |
| Q5 | A interface funcionou confortavelmente no tamanho de ecrã testado (`RNF-15`). | | | | | | |

---

## 7. Entrevista Qualitativa Pós-Teste

No final da sessão, o facilitador coloca estas sete questões abertas e regista todas as respostas para alimentar melhorias futuras do sistema:

1. **Comportamento esperado:** Alguma parte do protótipo reagiu de forma diferente daquela que esperava?
2. **Funcionalidade ou informação em falta:** Sentiu falta de algum dado, explicação ou opção para tomar a decisão com confiança?
3. **Tratamento de erros:** Em algum momento ocorreu um aviso ou bloqueio pouco claro, ou sentiu que faltava orientação sobre como corrigir o problema?
4. **Elementos desnecessários:** Houve alguma informação, botão ou secção no ecrã que considerou excessiva ou dispensável para a tarefa?
5. **Lógica e fluidez da navegação:** O percurso entre a lista de conteúdos, a vista de verificação e o portal público pareceu-lhe lógico e completo?
6. **Simplificação de passos:** Qual foi o passo mais demorado ou trabalhoso e de que forma poderia ser mais simples?
7. **Clareza da ação seguinte:** Houve algum instante em que ficou na dúvida sobre onde clicar ou qual era o passo seguinte?

Todo o feedback recolhido nesta entrevista e na grelha de observação deve ser consolidado num registo de melhorias priorizadas antes de qualquer evolução do protótipo para ambiente real.

---

## 8. Critérios de Aceitação do Teste de Usabilidade

- **RNF-13 e RF-18 aprovados** se **5 em 5 participantes** (ou pelo menos 80 % com mediana ≤ 180 s e máximo ≤ 300 s) concluírem a Tarefa T1 em **5 minutos ou menos**, sem erros críticos e sem ajuda do facilitador.
- **RNF-14 aprovado** se **5 em 5 participantes** responderem corretamente às 4 perguntas da Tarefa T3 sem ajuda e atribuírem média ≥ 4,0 na afirmação Q4.
- **RNF-02 confirmado em paralelo:** O ecrã de verificação exibe o tempo de carregamento medido no servidor, comprovando resposta inferior a **5 000 ms** durante as sessões.
