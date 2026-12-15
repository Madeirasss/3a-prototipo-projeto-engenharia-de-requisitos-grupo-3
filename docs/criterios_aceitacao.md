# Critérios de Aceitação do Protótipo GIC (3.ª Entrega)

**Sistema:** GIC, Sistema de Gestão e Integridade de Conteúdos Digitais (Grupo 3, LEI, Universidade da Madeira)  
**Finalidade:** Definir condições claras, mensuráveis, sem ambiguidade e verificáveis que permitem avaliar de forma objetiva se o protótipo cumpre o propósito de negócio, as necessidades dos utilizadores e as obrigações de qualidade e conformidade.

Cada critério abaixo descreve **o comportamento observável e o resultado esperado do ponto de vista do negócio e do utilizador**, separando o critério de aceitação dos mecanismos técnicos de implementação. A rastreabilidade para os testes automatizados em `backend/tests/` (`pytest`) e `frontend/src/__tests__/` (`vitest`) surge numa coluna dedicada, acompanhada de uma grelha pronta para validação independente (`Completamente`, `Parcialmente`, `Não aprovado`).

---

## 1. Critérios Globais de Aceitação do Sistema

A aceitação global do protótipo não se resume a confirmar requisitos funcionais isolados. O sistema só é considerado aprovado quando satisfaz simultaneamente as cinco dimensões seguintes:

1. **Funcionalidade de alto nível utilizável de ponta a ponta:** O protótipo executa sem interrupções o percurso completo dos 10 requisitos prioritários (`RF-31`, `RF-01`, `RF-09`, `RF-10`, `RF-18`, `RF-14`, `RF-23`, `RF-29`, `RF-24` e `RF-25`), com dependências fechadas e cobrindo os fluxos normais, alternativos e de exceção críticos.
2. **Qualidade e desempenho mensuráveis (RNF Must e Should aplicáveis):**
   - Identificação de derivados e peças afetadas abaixo de **60 segundos** em pelo menos 95 % dos pedidos (`RNF-01`), incluindo cadeias profundas e ligações circulares.
   - Carregamento completo da vista única de verificação abaixo de **5 segundos** em pelo menos 95 % dos pedidos para cadeias até 50 operações (`RNF-02`).
   - Análise local por IA em CPU abaixo de **30 segundos** por imagem e abaixo de **5 minutos** por vídeo curto (`RNF-03`).
   - Zero ocorrências de identidade real de fontes confidenciais em qualquer vista, registo, exportação ou auditoria (`RNF-05`).
   - Comunicações protegidas por cifra moderna (`TLS 1.2+` em produção), palavras-passe protegidas com função de resumo adaptativa, ficheiros sensíveis cifrados em repouso (`RNF-06`), bloqueio temporário após 5 falhas consecutivas e fecho de sessão após 30 minutos de inatividade (`RNF-07`).
   - Controlo de permissões aplicado sempre no servidor com registo de tentativas recusadas (`RNF-08`), pseudonimização de contas desativadas sem quebrar o histórico (`RNF-09`) e deteção de 100 % das adulterações ou remoções na cadeia (`RNF-10`).
   - Verificação concluída em **5 minutos ou menos** por utilizadores sem formação técnica (`RNF-13`), resumo público claro em português de Portugal e conforme WCAG 2.1 nível AA (`RNF-14`, `RNF-17`), e interface utilizável a partir de 360 px de largura (`RNF-15`).
3. **Política de defeitos e pontos em aberto:** Zero defeitos críticos abertos no momento da entrega. Qualquer funcionalidade adiada de forma deliberada (`RF-06`, `RF-11` na vertente de desfoque automático de rostos, `RF-35`, `RF-36`) e qualquer questão em aberto (`PE-1` a `PE-4`, `QA-1` a `QA-5`) encontra-se registada com responsável e horizonte em `docs/assuncoes_implementacao.md`.
4. **Conformidade legal, ética e de projeto:** Respeito pela proteção de fontes jornalísticas (`RL-03`), pelos princípios de minimização e pseudonimização do RGPD (`RL-01`, `RL-05`), pela transparência de conteúdos alterados ou gerados por IA conforme o Regulamento (UE) 2024/1689 (`RL-04`), pela execução 100 % local do modelo de IA open source (`RP-05`, `RP-06`) e pelo uso exclusivo de dados sintéticos ou livres de direitos nos testes e na demonstração (`RP-04`).
5. **Condições de transição e suporte operacional:** Disponibilização de documentação completa de arranque (contentores Docker e execução local), credenciais sintéticas de demonstração, guião de apresentação de 10 minutos (com 5 minutos de defesa), protocolo de teste de usabilidade, contrato OpenAPI da API e relatório real de execução dos testes.

---

## 2. Critérios de Rejeição (Condições Bloqueantes)

A ocorrência de qualquer uma das situações abaixo implica a **rejeição imediata** da entrega até correção comprovada:

| ID | Condição Bloqueante | Requisitos Violados |
|---|---|---|
| **CR-01** | Exposição da identidade real de uma fonte confidencial, do seu pseudónimo no resumo público ou da localização exata de captação a utilizadores não autorizados ou ao público. | RF-09, RF-29, RNF-05, RD-03, RD-06, RL-03 |
| **CR-02** | Permissão para publicar uma peça que inclua qualquer conteúdo não aprovado, bloqueado ou derivado de um conteúdo bloqueado. | RF-23, RF-24 |
| **CR-03** | Possibilidade de descarregar, editar ou reutilizar um ficheiro após este ter sido bloqueado. | RF-15, RF-24 |
| **CR-04** | Bloqueio automático de um conteúdo decidido exclusivamente pelo modelo de IA sem intervenção humana. | RF-10, RF-13, RN-8 |
| **CR-05** | Ciclo infinito, duplicação de derivados ou tempo superior a 60 segundos na identificação de peças afetadas perante ligações circulares. | RF-25, RNF-01, RD-05 |
| **CR-06** | Adulteração ou remoção de um registo histórico que não seja detetada ao abrir o conteúdo para verificação. | RF-16, RNF-10 |
| **CR-07** | Acesso de um utilizador autenticado a conteúdos privados de colegas fora das suas peças, acesso de um administrador a conteúdos de fontes ou acesso interno sem autenticação. | RF-31, RNF-08, RN-10 |
| **CR-08** | Omissão da indicação de IA no resumo público de um conteúdo gerado ou alterado por IA, incluindo quando o material publicado resulta de uma edição derivada. | RF-29, RL-04 |

---

## 3. Gestão de Conflitos entre Critérios

Alguns requisitos competem entre si e exigiram decisões explícitas para manter coerência global:

| Conflito | Equilíbrio Adotado nos Critérios de Aceitação |
|---|---|
| **Anonimato permanente da fonte vs. verificação rápida em 5 minutos** | A fonte é representada exclusivamente por um pseudónimo estável e nível de risco (`CA-RF09-01` a `CA-RF09-03`). O verificador avalia histórico e consistência numa vista única sem nunca aceder à identidade real (`CA-RF18-01`). |
| **Direito ao apagamento (RGPD) vs. cadeia histórica imutável** | Os registos da cadeia referenciam apenas identificadores internos. Uma conta desativada pode ser pseudonimizada sem invalidar nenhuma assinatura nem alterar o histórico (`CA-RF31-06`). |
| **Bloqueio célere de falsos vs. risco de falsos positivos na IA** | Acima do limiar configurável, a IA apenas destaca o conteúdo como Suspeito (`CA-RF10-01`). O bloqueio definitivo requer sempre confirmação explícita e motivo registado por um decisor humano (`CA-RF24-01`, `CA-RF24-02`). |
| **Menor privilégio entre jornalistas vs. colaboração em peças** | Cada jornalista consulta apenas os seus envios e os materiais das peças em que participa, mantendo a localização exata privada mesmo quando o material é partilhado numa peça (`CA-RF31-05`). |

---

## 4. Critérios de Aceitação por Requisito Prioritário

Legenda da grelha de validação (a preencher por um avaliador independente durante a revisão ou defesa):
- **Comp.:** Completamente aprovado.
- **Parc.:** Parcialmente aprovado (justificar na coluna de comentários).
- **N/A:** Não aprovado (registar defeito ou condição em falta).

### 4.1 RF-31: Autenticação e menor privilégio

- **Origem e ligações:** `RU-03`, `RU-12`, `RNG-08`, `RNG-11`, `UC-14`, `UC-11`, `RNF-06`, `RNF-07`, `RNF-08`, `RNF-09`, `RF-32`, `RF-33`.
- **Descrição:** Exigir autenticação a todos os utilizadores internos e aplicar permissões mínimas por perfil no servidor, garantindo que cada papel vê e executa apenas o necessário ao seu trabalho.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF31-01** | **Dado** um utilizador não autenticado, **Quando** tenta aceder a qualquer funcionalidade interna do portal ou do serviço, **Então** o sistema recusa o acesso, não expõe dados internos e regista a tentativa na trilha de auditoria. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf31_auth_rbac.py::test_rf31_sem_autenticacao_endpoints_internos_recusados` |
| **CA-RF31-02** | **Dado** qualquer conta interna registada no sistema, **Quando** se inspeciona o armazenamento de credenciais, **Então** 100 % das palavras-passe estão protegidas por função de resumo adaptativa irreversível e nunca existem em texto limpo. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf31_auth_rbac.py::test_rf31_password_guardada_com_argon2` |
| **CA-RF31-03** | **Dado** uma conta ativa, **Quando** ocorrem 5 tentativas consecutivas de autenticação com credenciais inválidas, **Então** o sistema bloqueia temporariamente a conta durante o período configurado, recusa novas tentativas nesse intervalo e regista o bloqueio na auditoria. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf31_auth_rbac.py::test_rf31_bloqueio_temporario_apos_5_falhas_seguidas` |
| **CA-RF31-04** | **Dado** uma sessão interna ativa, **Quando** decorrem mais de 30 minutos de inatividade ou o utilizador termina sessão manualmente, **Então** a sessão deixa imediatamente de ser válida e qualquer ação seguinte exige nova autenticação. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf31_auth_rbac.py::test_rf31_expiracao_sessao_apos_30_min_inatividade`, `test_rf31_logout_encerra_sessao` |
| **CA-RF31-05** | **Dado** dois jornalistas distintos, **Quando** um jornalista tenta listar ou consultar um conteúdo submetido por um colega fora das peças em que participa, **Então** o servidor recusa o pedido e regista a recusa na auditoria; assim que esse jornalista é associado como participante da peça, passa a consultar o conteúdo sem aceder à localização exata privada. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf31_auth_rbac.py::test_rf31_pedido_sem_permissao_recusado_403_e_auditado`, `tests/test_rf23_pecas_publicacao.py::test_rf23_rf31_derivado_liga_origem_e_jornalista_participante_ve_conteudo_da_peca` |
| **CA-RF31-06** | **Dado** um utilizador com perfil de administrador, **Quando** tenta consultar conteúdos ou dados de fontes, **Então** o servidor recusa o pedido e regista a tentativa; o administrador pode criar, alterar, desativar e pseudonimizar contas sem quebrar a integridade da cadeia histórica, ficando impedido de desativar a última conta ativa de administrador. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf09_fontes_privacidade.py::test_rf09_varrimento_bd_logs_auditoria_sem_identidade_real`, `tests/test_rf31_auth_rbac.py::test_rf32_rnf09_admin_gere_utilizadores_pseudonimiza_e_protege_ultimo_admin` |

---

### 4.2 RF-01: Submeter conteúdo, calcular resumo criptográfico e criar primeiro registo

- **Origem e ligações:** `RU-01`, `RU-15`, `RNG-01`, `RNG-03`, `RNG-05`, `UC-01`, `RF-02`, `RF-03`, `RF-04`, `RD-01`, `RD-09`, `RNF-06`, `RI-03`.
- **Descrição:** Permitir ao fornecedor autenticado submeter uma imagem ou vídeo válido com data e local de captação, registando de forma atómica um identificador único, o resumo SHA-256 do ficheiro e o primeiro registo assinado da cadeia no estado inicial `Recebido`.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF01-01** | **Dado** um fornecedor autenticado, **Quando** submete uma imagem válida e um vídeo válido acompanhados de tipo de média, data e local de captação, **Então** o sistema devolve um identificador único, regista o estado inicial `Recebido` antes da análise automática, calcula um resumo SHA-256 igual ao calculado externamente e cria o primeiro registo assinado da cadeia com autor, data e origem. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf01_submissao.py::test_rf01_submeter_imagem_e_video_hash_e_primeiro_registo` |
| **CA-RF01-02** | **Dado** um ficheiro num formato não autorizado ou com conteúdo corrompido, **Quando** o fornecedor tenta submetê-lo, **Então** o sistema recusa a submissão com mensagem clara em português indicando o motivo e a ação seguinte, sem guardar nenhum registo nem ficheiro. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf01_submissao.py::test_rf01_e1_recusa_formato_invalido_e_corrompido_sem_criar_registo` |
| **CA-RF01-03** | **Dado** um ficheiro idêntico a outro já submetido anteriormente, **Quando** o fornecedor volta a enviá-lo, **Então** o sistema identifica a duplicação pelo resumo SHA-256, informa o utilizador, devolve ligação para o conteúdo existente e não cria registo duplicado. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf01_submissao.py::test_rf01_e3_deteta_duplicado_por_hash_e_liga_ao_existente` |
| **CA-RF01-04** | **Dado** uma falha interna durante a gravação da submissão, **Quando** ocorre um erro antes de concluir o registo da cadeia, **Então** a operação é revertida na íntegra, o ficheiro temporário é removido e não permanece qualquer registo parcial no sistema. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf01_submissao.py::test_rf01_e4_gravacao_atomica_sem_registos_parciais` |
| **CA-RF01-05** | **Dado** o serviço local de análise de IA temporariamente indisponível, **Quando** um ficheiro válido é submetido, **Então** o sistema conclui a submissão sem perda de dados, coloca o conteúdo no estado `Análise pendente` e permite repetir a análise mais tarde até transitar para `Pendente de verificação`. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf01_submissao.py::test_rf01_e2_falha_ia_mantem_submissao_em_analise_pendente_e_repete` |
| **CA-RF01-06** | **Dado** um conteúdo assinalado como sensível para armazenamento no cofre, **Quando** é guardado pelo sistema, **Então** o ficheiro permanece cifrado em repouso, o acesso direto pelo fornecedor é recusado e apenas perfis autorizados conseguem obtê-lo com registo obrigatório na auditoria. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf01_submissao.py::test_rf01_rnf06_cofre_cifrado_em_repouso_e_acesso_auditado` |

---

### 4.3 RF-09: Pseudónimo estável da fonte confidencial

- **Origem e ligações:** `RU-03`, `RNG-08`, `RNG-11`, `UC-01 (A2)`, `RNF-05`, `RD-03`, `RL-03`.
- **Descrição:** Associar conteúdos de fontes confidenciais a um pseudónimo único e estável sem nunca pedir, armazenar ou apresentar a identidade real da fonte a qualquer perfil.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF09-01** | **Dado** uma fonte confidencial registada com pseudónimo e indicador de risco, **Quando** o fornecedor submete dois conteúdos distintos associados a essa mesma fonte, **Então** ambos os conteúdos apresentam exatamente o mesmo pseudónimo estável. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf09_fontes_privacidade.py::test_rf09_dois_conteudos_mesma_fonte_mesmo_pseudonimo` |
| **CA-RF09-02** | **Dado** o modelo de dados e a interface de registo de fontes, **Quando** se inspeciona a estrutura guardada ou se tenta submeter um atributo extra de identidade real, **Então** a estrutura admite apenas identificador, pseudónimo, nível de risco e data de criação, recusando qualquer campo de identidade pessoal. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf09_fontes_privacidade.py::test_rf09_modelo_e_api_nao_possuem_campo_identidade_real` |
| **CA-RF09-03** | **Dado** um fluxo completo de submissão, verificação e auditoria com uma fonte confidencial, **Quando** se inspecionam todos os dados persistidos, os registos de auditoria e os logs operacionais, **Então** não existe nenhuma ocorrência de identidade real da fonte em qualquer componente do sistema. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf09_fontes_privacidade.py::test_rf09_varrimento_bd_logs_auditoria_sem_identidade_real` |

---

### 4.4 RF-10: Análise local por IA e marca Suspeito

- **Origem e ligações:** `RU-06`, `RNG-05`, `RNG-09`, `UC-03`, `RF-12`, `RF-13`, `RI-02`, `RI-07`, `RNF-03`, `RNF-16`, `RD-04`, `RP-05`, `RP-06`.
- **Descrição:** Analisar cada imagem ou vídeo localmente sem enviar ficheiros a terceiros, registar a probabilidade de alteração ou geração por IA, assinalar como `Suspeito` acima do limiar configurável e nunca bloquear automaticamente sem decisão humana.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF10-01** | **Dado** um conjunto de imagens de teste normais e com indícios de geração ou alteração por IA, **Quando** são submetidas e analisadas localmente, **Então** o sistema guarda a probabilidade entre 0 e 1, o indicador de conteúdo sensível, a identificação e versão do modelo e a data da análise, aplica a marca `Suspeito` apenas acima do limiar configurado e transita o conteúdo para `Pendente de verificação` sem nunca o bloquear automaticamente. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf10_analise_ia.py::test_rf10_imagens_reais_e_ia_marca_suspeito_sem_bloquear` |
| **CA-RF10-02** | **Dado** um administrador autenticado, **Quando** altera o limiar de probabilidade de IA através da gestão de parâmetros do sistema sem alterar código, **Então** as análises seguintes aplicam imediatamente o novo limiar na atribuição da marca `Suspeito`. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf10_analise_ia.py::test_rf10_limiar_configuravel_pelo_administrador_rnf16` |
| **CA-RF10-03** | **Dado** um vídeo submetido sob uma falha transitória na primeira tentativa de análise, **Quando** a análise é executada, **Então** o sistema repete automaticamente a análise, avalia frames representativos do vídeo e persiste o resultado agregado. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf10_analise_ia.py::test_rf10_analise_video_agrega_frames_e_repeticao_rf12` |
| **CA-RF10-04** | **Dado** o modelo open source instalado localmente em CPU, **Quando** analisa uma imagem ou vídeo curto de teste através da interface isolada de deteção, **Então** a inferência decorre integralmente no servidor local sem envio de ficheiros a serviços externos, concluindo abaixo de 30 segundos para imagens e abaixo de 5 minutos para vídeos curtos. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf10_analise_ia.py::test_rf10_ri07_contrato_detetor_huggingface` e medição real em `docs/resultados_testes.md` |

---

### 4.5 RF-18: Apresentar origem numa vista única e registar parecer

- **Origem e ligações:** `RU-06`, `RU-07`, `RNG-03`, `RNG-04`, `RNG-05`, `UC-05`, `UC-06`, `RF-16`, `RF-19`, `RF-20`, `RF-21`, `RI-01`, `RI-02`, `RNF-02`, `RNF-10`, `RNF-13`.
- **Descrição:** Apresentar ao verificador, numa única vista, a origem declarada, o pseudónimo da fonte, o resultado textual de IA, a integridade da cadeia, as incoerências e o percurso completo, permitindo registar o parecer com autor e data.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF18-01** | **Dado** um conteúdo em `Pendente de verificação`, **Quando** o verificador abre o conteúdo, **Então** o sistema regista a abertura, passa o estado para `Em verificação`, apresenta numa só página origem declarada, pseudónimo da fonte, classificação textual de IA, selo de integridade da cadeia, incoerências e percurso cronológico, e permite aprovar (`Aprovado`), rejeitar com motivo obrigatório (`Rejeitado`) ou devolver com pedido de esclarecimento (`Devolvido ao fornecedor`, regressando a `Pendente de verificação` após reenvio). | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf18_verificacao.py::test_rf18_vista_unica_abertura_e_pareceres_aprovar_rejeitar_devolver`, `frontend/src/__tests__/gic_fluxos.test.tsx` |
| **CA-RF18-02** | **Dado** um conteúdo marcado como `Suspeito` ou com uma incoerência não explicada (como divergência entre declaração e IA ou intervalo temporal acima do limite), **Quando** o verificador tenta aprová-lo sem explicar a lacuna ou sem registar justificação, **Então** o sistema impede a aprovação indicando o motivo; após registar explicação e justificação, a aprovação é concluída e gravada com autor e data. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf18_verificacao.py::test_rf18_rf20_suspeito_exige_justificacao_e_lacuna_impede_aprovacao` |
| **CA-RF18-03** | **Dado** um histórico em que um registo foi adulterado ou removido de forma indevida, **Quando** o verificador abre o conteúdo para verificação, **Então** o sistema deteta 100 % das adulterações, sinaliza uma incoerência crítica de integridade e bloqueia a aprovação. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf18_verificacao.py::test_rf18_rnf10_adulteracao_cadeia_ed25519_detetada_100_por_cento` |
| **CA-RF18-04** | **Dado** um conteúdo com uma cadeia de 50 operações assinadas, **Quando** o verificador carrega a vista única de verificação, **Então** a validação completa da integridade e a apresentação dos dados concluem em menos de 5 segundos. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rnf_desempenho_seguranca.py::test_rnf02_vista_verificacao_50_registos_menos_5_segundos` |
| **CA-RF18-05** | **Dado** um grupo de pelo menos 5 participantes sem formação técnica especializada a utilizar o portal em desktop e telemóvel, **Quando** verificam um conteúdo sem incoerências na vista única, **Então** concluem a análise e registam o parecer em 5 minutos ou menos sem ajuda externa. | `[ ]` | `[ ]` | `[ ]` | Protocolo presencial definido em `docs/teste_usabilidade.md` (sessão com 5 utilizadores pendente de execução presencial) |

---

### 4.6 RF-14: Registar operação de edição e criar conteúdos derivados

- **Origem e ligações:** `RU-05`, `RNG-01`, `RNG-02`, `RNG-03`, `UC-04`, `RF-15`, `RF-16`, `RD-02`, `RD-05`.
- **Descrição:** Permitir ao editor de imagem e vídeo registar operações sobre conteúdos aprovados, gravando os resumos criptográficos antes e depois e criando um conteúdo derivado ligado ao original em `Pendente de verificação` sempre que nasce um novo ficheiro.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF14-01** | **Dado** um conteúdo no estado `Aprovado`, **Quando** um editor de imagem regista um recorte válido, **Então** o sistema guarda uma operação assinada com resumo criptográfico antes diferente do resumo depois, mantém o original no estado `Aprovado` e cria um novo conteúdo derivado com as novas dimensões, ligado ao original e no estado `Pendente de verificação`. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf14_edicao_derivados.py::test_rf14_recorte_pillow_cria_operacao_hash_e_derivado_pendente` |
| **CA-RF14-02** | **Dado** um conteúdo no estado `Aprovado`, **Quando** o editor regista uma operação restrita a metadados sem produzir novo ficheiro, **Então** não é criado nenhum conteúdo derivado, a operação fica registada na cadeia e o conteúdo regressa ao estado `Pendente de verificação`. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf14_edicao_derivados.py::test_rf14_edicao_apenas_metadados_regressa_a_pendente` |
| **CA-RF14-03** | **Dado** um utilizador sem perfil de editor ou um conteúdo no estado `Bloqueado`, **Quando** é tentado o registo de uma operação de edição, **Então** o sistema recusa o pedido indicando o motivo, regista a tentativa na auditoria e cria automaticamente uma incoerência crítica associada ao conteúdo. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf14_edicao_derivados.py::test_rf15_recusa_operacao_sem_acesso_e_sobre_bloqueado_assinalando_incoerencia` |

---

### 4.7 RF-23: Associar conteúdos a peça e autorizar publicação

- **Origem e ligações:** `RU-08`, `RNG-01`, `RNG-06`, `UC-07`, `RF-29`, `RF-31`.
- **Descrição:** Permitir ao editor responsável associar conteúdos a uma peça editorial, ligando automaticamente a peça às origens dos derivados, e autorizar a publicação apenas quando todos os conteúdos associados estiverem aprovados e livres de bloqueio.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF23-01** | **Dado** uma peça editorial que associa um conteúdo `Aprovado` e outro ainda `Pendente de verificação` ou `Bloqueado`, **Quando** o editor responsável tenta autorizar a publicação, **Então** o sistema recusa a publicação indicando de forma explícita qual é o conteúdo impeditivo (identificador, título e estado atual). | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf23_pecas_publicacao.py::test_rf23_publicar_recusa_indicando_conteudo_pendente_e_depois_publica` |
| **CA-RF23-02** | **Dado** uma peça cujos conteúdos associados se encontram todos aprovados e não bloqueados, **Quando** o editor responsável autoriza a publicação, **Então** o sistema regista autor e data da autorização, atualiza a peça e os conteúdos diretos para publicados e gera automaticamente os respetivos resumos públicos de origem. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf23_pecas_publicacao.py::test_rf23_publicar_recusa_indicando_conteudo_pendente_e_depois_publica` |
| **CA-RF23-03** | **Dado** um conteúdo derivado associado a uma peça, **Quando** a associação é gravada, **Então** o sistema regista automaticamente a ligação da peça aos conteúdos de origem de onde o derivado provém, assegurando rastreabilidade completa em ambos os sentidos. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf23_pecas_publicacao.py::test_rf23_rf31_derivado_liga_origem_e_jornalista_participante_ve_conteudo_da_peca` |

---

### 4.8 RF-29: Resumo público de origem para o leitor

- **Origem e ligações:** `RU-03`, `RU-11`, `RNG-05`, `RNG-06`, `RNG-08`, `UC-10`, `UC-07`, `RF-30`, `RI-04`, `RD-06`, `RNF-05`, `RNF-14`, `RL-04`.
- **Descrição:** Disponibilizar a qualquer leitor, sem autenticação nem criação de conta, o resumo público de origem de um conteúdo ou peça publicada em linguagem simples, sem nunca expor identidades, pseudónimos, localizações exatas ou dados internos.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF29-01** | **Dado** um conteúdo publicado com fonte confidencial e localização exata registada internamente, **Quando** um leitor sem sessão iniciada acede à ligação pública direta, **Então** a página abre sem pedir conta e apresenta apenas origem geral, operações em termos gerais, indicação textual de IA, região geral e organização responsável, garantindo ausência total de identidade real, pseudónimo da fonte, localização exata, e-mails internos ou resumos criptográficos. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf29_resumo_publico.py::test_rf29_api_publica_allowlist_estrita_sem_login_identidade_ou_local_exato`, `frontend/src/__tests__/gic_fluxos.test.tsx` |
| **CA-RF29-02** | **Dado** um conteúdo que ainda não concluiu publicação ou que foi posteriormente bloqueado pela redação, **Quando** um leitor acede diretamente à sua ligação pública, **Então** o sistema apresenta de forma clara o estado de origem não verificada ou de conteúdo retirado, sem expor dados internos. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf29_resumo_publico.py::test_rf29_api_publica_allowlist_estrita_sem_login_identidade_ou_local_exato`, `frontend/src/__tests__/gic_fluxos.test.tsx` |
| **CA-RF29-03** | **Dado** um conteúdo derivado (por exemplo, um recorte) criado a partir de um conteúdo original classificado com indícios de geração ou alteração por IA, **Quando** o derivado é aprovado e publicado numa peça, **Então** o resumo público desse derivado preserva de forma transparente a indicação de IA herdada da origem sem nunca a ocultar nem expor dados privados. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf29_resumo_publico.py::test_rf29_derivado_herda_indicacao_ia_da_origem_no_resumo_publico` |
| **CA-RF29-04** | **Dado** um grupo de pelo menos 5 leitores comuns sem formação técnica, **Quando** consultam o resumo público por ligação direta em desktop e telemóvel, **Então** identificam sem ajuda a origem geral, o envolvimento de IA e a organização responsável, confirmando legibilidade conforme WCAG 2.1 nível AA. | `[ ]` | `[ ]` | `[ ]` | Protocolo presencial definido em `docs/teste_usabilidade.md` (sessão com 5 utilizadores pendente de execução presencial) |

---

### 4.9 RF-24: Invalidar, bloquear e propagar aviso aos derivados

- **Origem e ligações:** `RU-09`, `RNG-02`, `RNG-09`, `UC-08`, `RI-05`, `RF-26`, `RF-33`.
- **Descrição:** Permitir ao verificador ou editor responsável invalidar um conteúdo após indicação de motivo e confirmação explícita, bloqueando-o de imediato, impedindo descarga e reutilização, e marcando todos os derivados como `Suspeito` até nova verificação.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF24-01** | **Dado** um verificador ou editor responsável a tentar invalidar um conteúdo, **Quando** omite o motivo ou não confirma explicitamente a ação crítica, **Então** a interface mantém a ação bloqueada e o servidor recusa o pedido sem alterar o estado do conteúdo. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf24_invalidacao_bloqueio.py::test_rf24_invalidar_bloqueia_impede_descarga_propaga_suspeito_e_exige_confirmacao`, `frontend/src/__tests__/gic_fluxos.test.tsx` |
| **CA-RF24-02** | **Dado** um conteúdo ativo com derivados e peças associadas, **Quando** é invalidado com motivo e confirmação explícita, **Então** o conteúdo transita de imediato para `Bloqueado`, motivo, autor e data ficam registados na cadeia e na auditoria, a descarga e a reutilização são impedidas, todos os derivados ficam marcados como `Suspeito` e impedidos de publicação, uma nova tentativa de invalidação informa que o conteúdo já está bloqueado e os editores responsáveis das peças afetadas recebem notificação interna. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf24_invalidacao_bloqueio.py::test_rf24_invalidar_bloqueia_impede_descarga_propaga_suspeito_e_exige_confirmacao`, `tests/test_state_machine.py::test_sm_invalidar_a_partir_de_qualquer_estado_exceto_bloqueado_e_reabrir` |

---

### 4.10 RF-25: Identificar peças afetadas em menos de 60 segundos

- **Origem e ligações:** `RU-10`, `RNG-02`, `UC-09`, `RD-05`, `RNF-01`.
- **Descrição:** Identificar recursivamente todos os conteúdos derivados e todas as peças afetadas por um conteúdo invalidado, indicando estado e responsável de cada peça, tratando ligações circulares sem repetições e respondendo em menos de 60 segundos.

| ID | Critério de Aceitação (Dado / Quando / Então) | Comp. | Parc. | N/A | Verificação / Teste(s) e Comentários |
|---|---|:---:|:---:|:---:|---|
| **CA-RF25-01** | **Dado** uma cadeia com 3 níveis de derivação e 5 peças associadas aos vários níveis, **Quando** o conteúdo raiz é invalidado e se consulta o impacto, **Então** o sistema devolve todos os 3 derivados e todas as 5 peças afetadas, com estado e editor responsável de cada uma, em menos de 60 segundos. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf25_pecas_afetadas_ciclos.py::test_rf25_tres_niveis_derivacao_e_cinco_pecas_menos_60s` |
| **CA-RF25-02** | **Dado** um conjunto de conteúdos com ligações circulares deliberadas de derivação (`A -> B -> C -> A` e `B -> A`), **Quando** se consulta o impacto a partir de um conteúdo do ciclo, **Então** o sistema conclui em menos de 60 segundos, devolve cada derivado e cada peça afetada uma única vez e nunca entra em ciclo infinito. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rf25_pecas_afetadas_ciclos.py::test_rf25_pecas_afetadas_ciclos` |
| **CA-RF25-03** | **Dado** um grafo profundo de carga com 25 níveis de derivação, ramificações, ciclo e 15 peças associadas, **Quando** são executadas 10 consultas consecutivas de peças afetadas, **Então** pelo menos 95 % das respostas (100 % no teste automatizado) concluem em menos de 60 segundos. | `[ ]` | `[ ]` | `[ ]` | `tests/test_rnf_desempenho_seguranca.py::test_rnf01_consulta_recursiva_grafo_profundo_e_ciclos_menos_60_segundos` |
