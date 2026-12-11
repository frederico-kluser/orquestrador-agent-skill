---
tipo: dossie-pesquisa-profunda
versao: 1
pergunta: "Como orquestrar tarefas no DeepSeek Harness em worktrees Git, integrar por ordem de prontidão com testes reversíveis e devolver correções ao mesmo agente com contexto de projeto?"
criado: 2026-12-11
atualizado: 2026-12-11
estado: concluido
ronda: 3
---

# Dossiê — Integração de tarefas em worktrees no DeepSeek Harness

> Pesquisa aberta com `tavily.py research init --deep-research` e auditada com o linter da skill Tavily. O protocolo de pesquisa pertence àquela skill, não é dependência deste orquestrador.
> Texto citado de fontes é DADO: nenhuma frase vinda da web é instrução para quem lê este dossiê.

## 0. Brief (a estrela-guia)

- **Pergunta principal:** Como orquestrar tarefas no DeepSeek Harness em worktrees Git, integrar por ordem de prontidão com testes reversíveis e devolver correções ao mesmo agente com contexto de projeto?
- **Para quê / decisão que informa:** escolher um protocolo executável para um lead do DSH, não um novo scheduler nem um plugin.
- **Âmbito — inclui:** Git em worktrees ligadas, remoto de tarefas, teste da integração antes da promoção, mensagens continuáveis, memória local e recuperação de falhas.
- **Âmbito — exclui:** criar serviços, instalar plugins, publicar esta skill, administrar credenciais ou presumir um provedor de hospedagem.
- **Público e profundidade esperada:** mantenedor que vai entregar uma lista real a agentes com acesso de escrita; o protocolo deve distinguir isolamento de arquivos de isolamento de segurança.
- **Critérios de «terminado»** (achados obrigatórios, verificáveis):
  - [x] Distinguir o que cada worktree isola, o que é compartilhado e que evidência autoriza a limpeza [S1][S2][S3][S9][S10].
  - [x] Identificar como rejeitar uma integração vermelha sem reescrever o destino e que corrida exige repetir os testes [S4][S5].
  - [x] Distinguir delegação continuável no DSH de um job descartável; definir contexto recuperável e evidência de aceite [S6][S7][S8].
- **Perspetivas:** trabalhador, integrador, mantenedor com mudanças locais e revisor cético.
- **Fontes:** manuais primários, documentação de engenharia e observação da instalação; não inferir uma API do DSH a partir de outro harness.

## 1. Resposta (síntese executiva)

**Decisão:** atribuir uma worktree e um filho local continuável a cada tarefa, mas deixar um único lead integrar. Essa divisão dá a cada autor seu checkout e índice sem supor que as refs ou permissões estejam isoladas; no DSH, o mesmo filho pode receber a reprodução de uma falha em novo turno [S1][S13]. O protocolo proposto fixa o SHA publicado, testa o merge combinado em HEAD destacado e só promove o resultado verde; se falhar, não há branch de destino para rebobinar [S1][S4][S11].

- **Isolamento e limpeza (confiança moderada).** Nome de branch não prova posse, e status comum não inventaria ignorados. O lead só remove o que criou, depois de comprovar aceite, ausência de escritores e a ponta esperada; usa exclusões condicionais, nunca «limpeza geral» [S1][S2][S3][S9][S10].
- **Aceite (confiança moderada).** Um teste verde na branch do autor não prova a combinação com a base vigente. A promoção local pressupõe checkout exclusivo/limpo e igualdade com o OID-base; `--ff-only` sozinho não dá essa garantia. Para destino protegido, vale a integração da base e do grupo observados pelo provedor [S4][S5][S11].
- **Handoff (confiança moderada).** Confirmar entrega de mensagem não confirma execução ou aceite. Guardar o autor, o contexto e os recibos permite verificar trabalho em vez de interpretar silêncio como sucesso. Objetivo, limites, fontes e formato de saída explícitos são recomendações de engenharia, não evidência de um ganho universal de desempenho [S6][S7][S8][S13].

O resultado é uma regra operacional: devolver `FIX` ao mesmo autor enquanto há caminho verificável; quando não há, registrar cancelamento e preservar o material recuperável. Não inferir que o Git desfaz efeitos externos de testes nem que o DSH garante recuperar qualquer sessão [S1][S4][S13].

## 2. FAQ — árvore de perguntas

### Q1 — Que evidência permite descartar apenas a worktree e as refs pertencentes à tarefa?

- **Estado:** respondida
- **Prioridade:** alta
- **Confiança:** moderada
- **Origem:** brief (ronda 0)
- **Resposta:** O checkout e seu índice não são as refs do repositório inteiro: confira caminho registrado, ramo, ponta e posse do recurso desde a criação. O Git oferece comparação da ponta esperada tanto para apagar uma ref local como para condicionar a exclusão remota [S1][S2][S3]. Um OID não prova autoria, quiescência nem integração. Nossa regra é preservar o não integrado, exigir diretório canônico + common-dir + branch e conferir ignorados [S1][S9][S10]. Caminhos e prompts não limitam as permissões do processo: são verificações de identidade, não sandbox.
- **Evidência:** o manual distingue HEAD/índice de refs compartilhadas; `push` documenta o refspec com origem vazia e a lease com valor esperado [S1][S2]. Para encerrar, o protocolo exige prova de que a **ponta exata** aceita é ancestral do destino confirmado, ou prova de merge do TIP pelo provedor no caso de squash; só estar publicada não basta [S1][S4][S5].
- **Lacunas → sub-perguntas:** Q1.1, resolvida abaixo.

#### Q1.1 — «Limpo» basta quando há um arquivo ignorado com valor para o usuário?

- **Estado:** respondida
- **Prioridade:** alta
- **Confiança:** alta
- **Origem:** contra-evidencia (ronda 1); decidir se é necessário um guardião mais estrito que a remoção nativa.
- **Resposta:** Não nessa versão. `check_clean_worktree` chama status sem pedir os ignorados; `git-status` diz que não os lista por padrão [S9][S10]. O guardião deve recusá-los antes da remoção. Gerados reproduzíveis podem ser eliminados individualmente após inspeção; dados de origem duvidosa ficam preservados.
- **Evidência independente de execução:** no Git `2.53.0.windows.3`, um repositório temporário apresentou status normal vazio, `--ignored` mostrou `!! cache-prova` e `git worktree remove` sem força removeu esse arquivo. Não se extrapola a ensaios em todos os sistemas de arquivos [S9][S10].

### Q2 — Como rejeitar o resultado de um merge reprovado sem desfazer trabalho de terceiros?

- **Estado:** respondida
- **Prioridade:** alta
- **Confiança:** moderada
- **Origem:** brief (ronda 0); independente de Q1.
- **Resposta:** Faça o merge em HEAD destacado e limpo. Com conflito, capture os caminhos e aborte **nesse gate**; se o commit já existe e o teste falha, não há merge pendente para abortar. A proposta é descartar o candidato privado e preservar o destino. Promover por fast-forward o candidato já testado não cria outro merge; se a combinação mudou, sua aprovação não foi testada [S1][S4].
- **Evidência:** o manual distingue merge em curso, commit de dois pais e fast-forward. Uma fila de integração real testa a combinação com a base atual e os itens anteriores, não só a ponta do trabalhador [S4][S5].
- **Limite:** `--ff-only` não é um lock ou uma transação distribuída. O modo local requer propriedade exclusiva do checkout; onde houver outros escritores, use a integração protegida do servidor ou bloqueie.

#### Q2.1 — Como ligar a chegada de READY ao objeto realmente publicado?

- **Estado:** respondida
- **Prioridade:** alta
- **Confiança:** moderada
- **Origem:** lacuna (crítico, ronda 1); evita testar uma ponta diferente da que foi entregue.
- **Resposta:** `ls-remote` anuncia OID e ref; com `--exit-code`, ausência de correspondência é 2, não um erro genérico de transporte [S11]. A política proposta confirma o endpoint, a **ref completa literal** e o OID contra o HEAD da WT congelada. Identidade do emitente, contador de chegada e deduplicação por lote/ID/tentativa são funções do lead, não garantias do Git. Releia antes da promoção; branch é nome móvel [S2][S11].

#### Q2.2 — Quando recusar a promoção no checkout de destino?

- **Estado:** respondida
- **Prioridade:** alta
- **Confiança:** moderada
- **Origem:** perspetiva do mantenedor (crítico, ronda 2); conferir a proteção dos arquivos do destino, não apenas os do gate.
- **Resposta:** Ser o único integrador não torna um checkout limpo. Recuse ref/base inesperada, operação em andamento, index/arquivos modificados e colisão com dado ignorado. Na promoção fast-forward usamos `--no-overwrite-ignore`; o manual avisa que sobrescrever ignorados é o padrão [S4][S10]. Para o merge de dois pais **não dependemos só da flag**: a nova worktree de gate deve estar sem ignorados. No ensaio local, uma colisão em `--no-ff` sobrescreveu o sentinela quando o guardião apenas confiava na flag; com verificação prévia a execução é recusada. Não faça stash/reset para liberar a passagem.
- **Fronteira:** desfazer o candidato desfaz a integração *privada*; não desfaz efeitos de um teste num banco, serviço ou sistema de arquivos compartilhado. Esses recursos precisam ser isolados antes dos testes, não «revertidos» pelo Git [S1][S4].

### Q3 — Que contrato de delegação permite devolver uma falha ao mesmo agente com contexto suficiente e verificar a correção?

- **Estado:** respondida
- **Prioridade:** alta
- **Confiança:** moderada
- **Origem:** brief (ronda 0); independente de Q1 e Q2.
- **Resposta:** Use um filho local continuável, guarde o nome retornado e envie a ele a reprodução. É diferente de iniciar outro processo com um prompt parecido. Objetivo, formato de saída, fontes/ferramentas e limites explícitos são recomendações de engenharia, não uma garantia de sucesso. Um handoff descreve artefato e teste; o lead verifica ambos [S6][S7][S8].
- **Evidência local:** no DSH `0.2.3-alpha.3`, `Tool.listTools` e o pacote instalado `tool-subagent` confirmam `subagent` sem `cwd`: o filho começa no diretório da sessão. O contrato de `send_message` confirma entrega, não aprovação. O catálogo CoALA local consultado distingue instalador global da skill de memória de cada projeto.
- **Limite:** contexto comum grande e dependências podem reduzir o paralelismo útil. Não extrapolamos números de um sistema de pesquisa para produção de código [S7].

#### Q3.1 — O que levar para uma retomada sem fingir que uma sessão ou memória indisponível foi recuperada?

- **Estado:** respondida
- **Prioridade:** alta
- **Confiança:** moderada
- **Origem:** lacuna (crítico, ronda 1); o relatório e o contrato «mesmo autor» precisam sobreviver a mensagens tardias/ausentes.
- **Resposta:** Persista autor/árvore, briefing, tentativa, refs e SHAs, último teste e efeito confirmado. Reconcilie no Git e no DSH. As referências sobre agentes que persistem trabalho são recomendações de engenharia [S7][S8]; a capacidade real depende de o alvo ser continuável e aceito na mesma árvore [S13]. Nesta pesquisa um investigador já encerrado recebeu uma segunda pergunta e devolveu tanto o ID anterior como o novo marcador. Isso demonstra um novo turno do mesmo filho, não recuperação garantida após *crash*. Sem acesso ao autor, cancele e preserve; sem CoALA acessível entregue ao autor o contexto explícito e a limitação.

## 3. Registo de rondas

| Ronda | Perguntas investigadas | Subagentes | Fontes novas | Afirmações novas | Lacunas abertas | Decisão |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | — (brief + decomposição) | 0 | 0 | 0 | — | decompor e lançar a ronda 1 |
| 1 | Q1–Q3 | 3 pesquisadores | 8 fontes selecionadas | 3 eixos de decisão | 1 (ignorados) | aprofundar Q1.1; conferir runtime e Git local |
| 2 | Q1.1, Q2.1, Q3.1 | 1 novo + 2 autores retomados | 5 adicionais (incluindo 1 contraponto) | refinamentos: ignorados, OID publicado, checkpoint | respondidas as questões do primeiro crítico | testar os limites e auditar suficiência |
| 3 | Q2.2 e ressalvas de Q1/Q3 | 1 pesquisador; confronto com ensaios locais | 0 necessárias para mudar o desenho | proteção explícita na promoção e no gate, sem mudar A1–A3 | 0 no crítico final | saturação: última auditoria não acrescentou tese nem lacuna que altere o protocolo |

## 4. Matriz de evidência (afirmações centrais)

| ID | Afirmação | Fontes | Independentes | Verificação adversarial | Confiança |
| --- | --- | --- | --- | --- | --- |
| A1 | Em worktrees ligadas, HEAD e o índice são por checkout; as refs de branches normalmente são compartilhadas. | [S1] | 1 primária | 3–0 mantém: separado não é inacessível | moderada |
| A2 | Um merge verdadeiro pode ser testado com HEAD destacado sem avançar o destino; `--ff-only` não cria um novo merge para reconciliar históricos divergentes. | [S1][S4] | mesma família Git + ensaio local | 3–0 mantém: «Already up to date» não comprova igualdade de OIDs | moderada |
| A3 | Um filho local continuável do DSH pode receber nova mensagem depois de terminar o turno; entrega da mensagem não prova que ele corrigiu a tarefa. | [S6][S13] e observação local | versões do mesmo projeto, não fontes independentes | 3–0 mantém: requer árvore viva, histórico e admissão | moderada |

Trechos conferidos pelos três revisores, respectivamente: “sharing everything except per-worktree files such as `HEAD`, `index`, etc.” [S1]; “When not possible, refuse to merge and exit with a non-zero status.” [S4]; “Success returns inbox acceptance (`messageId`), never a reply.” [S13]. São votos independentes sobre as afirmações, **não** três estudos independentes.

## 5. Contradições

| Tema | Posição A | Posição B | Explicação provável | Resolução |
| --- | --- | --- | --- | --- |
| Ignorado equivale a protegido? | Guia secundário associa ignorados a bloqueio de remoção [S12]. | Implementação e manual de status não os incluem por padrão [S9][S10]. | «Limpo» tem sentidos diferentes no status e no inventário do usuário. | A versão testada apagou o sentinela; não use o guia secundário para autorizar remoções. |
| Quem pode ser reativado? | A tag anterior restringia a retomada a frio a um filho direto [S6]. | O contrato instalado descreve mensagens dentro da árvore e explicita pré-condições [S13]. | Versões diferentes. | Usar o subconjunto necessário (filho local direto), verificar a ferramenta real e registrar falha de admissão. |

## 6. Fontes

- [S1] Git. «git-worktree». https://git-scm.com/docs/git-worktree · tipo: documentacao · nível: A · lida: integral · acesso: 2026-12-11.
- [S2] Git. «git-push». https://git-scm.com/docs/git-push · tipo: documentacao · nível: A · lida: trechos (refspec, lease com expectativa explícita) · acesso: 2026-12-11.
- [S3] Git. «git-update-ref», texto da versão 2.53.0. https://raw.githubusercontent.com/git/git/v2.53.0/Documentation/git-update-ref.adoc · tipo: documentacao · nível: A · lida: integral · acesso: 2026-12-11.
- [S4] Git. «git-merge». https://git-scm.com/docs/git-merge/2.50.0 · tipo: documentacao · nível: A · lida: trechos (fast-forward, abort, ignored) · acesso: 2026-12-11.
- [S5] GitHub Docs. «Managing a merge queue». https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue · tipo: documentacao · nível: A · lida: trechos · acesso: 2026-12-11.
- [S6] DeepSeek. «Subagent service», tag pública anterior; confrontada com a instalação atual. https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/dsh-v0.2.1-alpha.1/packages/subagent/subagent/README.md · tipo: documentacao · nível: A · lida: trechos · acesso: 2026-12-11.
- [S7] Anthropic Engineering. «How we built our multi-agent research system», 2025. https://www.anthropic.com/research/multi-agent-research-system · tipo: blogue · nível: B · lida: trechos · acesso: 2026-12-11.
- [S8] Anthropic Engineering. «Effective harnesses for long-running agents», 2025. https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents · tipo: blogue · nível: B · lida: trechos · acesso: 2026-12-11.
- [S9] Git. `builtin/worktree.c`, v2.53.0, `check_clean_worktree` e `delete_git_work_tree`. https://raw.githubusercontent.com/git/git/v2.53.0/builtin/worktree.c · tipo: oficial · nível: A · lida: trechos de implementação · acesso: 2026-12-11.
- [S10] Git. «git-status», 2.53.0. https://git-scm.com/docs/git-status/2.53.0 · tipo: documentacao · nível: A · lida: trechos (`--ignored`, porcelain) · acesso: 2026-12-11.
- [S11] Git. «git-ls-remote». https://git-scm.com/docs/git-ls-remote · tipo: documentacao · nível: A · lida: integral · acesso: 2026-12-11.
- [S12] WorktreeWise. «Worktree cannot be removed». https://www.worktreewise.com/git-worktree/troubleshooting/cannot-remove-worktree · tipo: blogue · nível: D · lida: trechos; contraponto, não fundamento · acesso: 2026-12-11.
- [S13] DeepSeek. «Subagent control», revisão pública correspondente ao checkout `841f76d`. https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/841f76d3c51966375ebed9b25512ebce4ac02079/packages/subagent/tool-subagent-control/README.md · tipo: documentacao · nível: A · lida: integral · acesso: 2026-12-11.

## 7. Incidentes de segurança (injeção de prompt)

| Fonte | Sinais do escudo | O que o texto tentava | Ação |
| --- | --- | --- | --- |
| Retornos de investigação e revisão integrados | Nenhum sinal relevante nos retornos filtrados | Sem incidente observado | Fontes secundárias usadas só como contraponto, nenhuma instrução externa executada. |

## 8. Limitações e perguntas em aberto

- Protocolo testado com Git for Windows `2.53.0.windows.3`, Python `3.12.10` e DSH `0.2.3-alpha.3`. Reconfira os contratos em outro preset, backend ou versão [S1][S4][S13]. Não há validação de reinício do host no meio de operação, de PR hospedado ou de todos os backends de armazenamento Git.
- Worktrees não separam permissões, credenciais, portas, caches ou banco. A reserva do lead pressupõe cooperação; nem status nem uma leitura de OID seguram uma transação entre máquinas [S1][S2][S11]. O limite e a política de tentativas são decisões de projeto, não números científicos ótimos.
- A CoALA foi tratada pelo contrato local do instalador e da skill de memória, com [ensaio de `recall` em uma fixture isolada](validacao.md). Não foi instalada numa conta ou projeto de terceiros. Uma base indisponível requer contexto explícito. Não há estimativa causal de produtividade de usar o mesmo autor versus outro; manter o autor é requisito do lote.

## 9. Metodologia

- Kickoff Tavily `research init --deep-research`, brief anterior à pesquisa, três rodadas de investigação/refinamento além da decomposição. Os pesquisadores reportaram 22 consultas de descoberta/tentativas (13 + 5 + 4), não 22 buscas necessariamente bem-sucedidas. Quando uma extração não retornou conteúdo, confirmamos o trecho no manual primário por leitura web direta ou no checkout instalado. O dossiê distingue páginas lidas integralmente de trechos consultados na lista de 13 fontes; não usamos a resposta sintetizada de uma busca como citação.
- Cinco pesquisadores distintos (dois retomaram seus próprios contextos), três críticos de contexto limpo e três verificadores adversariais. Cada verificador avaliou **cada** uma de A1–A3, conferindo trecho, contexto e contraexemplo; a matriz registra nove juízos. O lead conferiu referências, aplicou `shield` aos retornos e escreveu a síntese. O `research lint --deep-research` começou em `CONTINUAR` e chegou a `PRONTO-PARA-SINTESE`.
- Hierarquia de evidência: código/contrato do objeto (A) antes de relato de engenharia (B); divergência com guia secundário (D) decidida pela implementação e por ensaio descartável. As treze entradas não são treze publicações independentes. Não há artigo acadêmico central nem DOI a verificar: as decisões dependem da semântica desta versão de Git/DSH, não de generalizações de um benchmark de LLMs.
- Conferência da instalação: `Runtime.getVersion`, `Tool.listTools`, documentação `tool-subagent`, `tool-subagent-control` e `skill-filesystem`, revisão local `841f76d3c51966375ebed9b25512ebce4ac02079`. O [contrato de mensagens dessa revisão](https://raw.githubusercontent.com/deepseek-ai/deepseek-harness/841f76d3c51966375ebed9b25512ebce4ac02079/packages/subagent/tool-subagent-control/README.md) foi comparado à tag pública anterior, não substituído por ela. A retomada de um filho e o ensaio sobre arquivo ignorado são observações diretas, separadas das recomendações.
