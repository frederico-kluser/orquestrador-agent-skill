# Escrever a ordem de trabalho e devolver um fix

O lead entrega **um briefing autocontido por tarefa**, não cola o backlog inteiro. Preencha os campos abaixo com fatos da revisão certa. Onde houver duas alternativas, escolha uma; não deixe variáveis por preencher no prompt enviado.

Itens **adicionados durante a execução** usam este mesmo modelo, com `START` recalculado (destino atual ou dependência já aceita), `ID` sem colisão, e a nota de que o autor não recebe o backlog antigo — só o próprio item, o contexto recuperado e o contrato de entrega.

## Memória: escolher o bloco antes de enviar todo prompt de desenvolvimento ou correção

**Se a CoALA local existir:** resolva o nome e o caminho reais; «CoALA» sozinho não é uma invocação. Carregue a skill no lead (`skill({"name":"NOME-LOCAL-EXATO"})`); se só houver a instalação em disco e não o registro no catálogo, leia as instruções locais diretamente. Execute o `map`/`recall` indicado por ela, selecionando decisões e símbolos pertinentes. Anote quais arquivos confirmam a decisão e em que SHA. Cole **literalmente** este bloco, já resolvido, no prompt do filho:

```text
MEMÓRIA DO PROJETO: primeira ação de contexto: chame skill({"name":"{nome exato da CoALA DESTE projeto}"}).
Se ela existe em disco mas não aparece no seu catálogo, leia {caminho verificado do SKILL.md local}.
Siga o procedimento local de recuperação. Consulte a partir da sua worktree somente quando a instalação/base
daquela cópia for válida e própria. Não use o instalador global, a memória de outro projeto ou um banco compartilhado.
Pacote recuperado pelo lead em {SHA}: {decisão, restrição e razão}; {nota/ID → arquivo:símbolo ou linhas};
{contrato e teste que o exercita}. Confirme em {arquivos relativos à sua WT}. Avise se o código divergir.
```

Uma worktree nova pode ter os scripts versionados e **não** ter o SQLite ignorado. `map`/`recall` de algumas instalações também sincronizam e escrevem no banco. Não copie bancos/WAL, não faça symlink para o banco do checkout principal e não faça múltiplos workers escreverem na memória canônica. Nessa situação o filho carrega as **instruções** locais e usa o pacote recuperado pelo lead; se faltarem dados, pede ao lead uma consulta específica. Registre a limitação, não «sem memória» por engano.

**Se não houver memória do projeto ou ela estiver inacessível:** não invente um nome. O bloco substituto ainda tem de permitir começar:

```text
CONTEXTO EXPLÍCITO: CoALA {não encontrada no projeto | existe mas não pôde ser consultada: motivo}.
Revisão {SHA}; instruções de desenvolvimento: {arquivo e regras aplicáveis}.
Fluxo atual {entrada → símbolo → saída}; fonte {arquivo:símbolo/linhas}; consumidor e contrato {…}.
Decisões verificadas e razão {…}; dependências já aceitas {ID/SHA ou nenhuma}; não alterar {invariantes}.
Runner/versão e comandos reais {…}; caso nominal, caso-limite e regressão {…}. Dúvidas remanescentes {…}.
```

## Primeiro prompt → `subagent({name, description, prompt})`

```text
PAPEL E IDENTIDADE
Você implementa apenas {ID}, lote {RUN}, tentativa 1. Integrador e destinatário das mensagens: {nome do lead}.
REPO={absoluto}, WT={absoluto reservado}, BR={nome curto}, REMOTE={nome verificado}, START={OID completo}.
Guardião confiável da skill={caminho absoluto de scripts/wt.py}; Python={executável}.

RESULTADO OBSERVÁVEL
{Quem precisa do quê e por quê. Exemplo de entrada → saída.} Fora de escopo: {não objetivos}.
Aceite: AC1 {observável}; AC2 {caso-limite/erro}; AC3 {regressão/compatibilidade}.

CONTEXTO E REGRAS DO REPOSITÓRIO
{Cole UM dos blocos de memória/contexto acima, com valores reais.}
Pode escrever em {arquivos/áreas}; outras tarefas são donas de {áreas}. Interfaces a manter {…}.
Stack/versões, estilo e convenção de commits: {…}. Testes do projeto: {comando, cwd, retorno esperado}.
Limites: {recursos locais, porta/DB exclusiva, prazo/orçamento se houver}; sem deploy ou serviços de produção.

EXECUÇÃO
1. Para cada shell use workdir=WT. Confirme raiz canônica, BR e START com o guardião check antes da primeira
   edição. Para ler/escrever use caminhos ancorados em WT. Se uma ferramenta só aceitar caminhos relativos
   à sessão e não puder atingir WT sem escapar às permissões, pare: não aplique o patch na raiz por engano.
2. Leia os arquivos apontados. Faça a menor mudança que satisfaça os aceites; acrescente teste que falharia
   antes da correção, quando cabível. Não masque falha, desative teste, troque dependência ou mude contrato
   fora do escopo sem combinar. Um arquivo, uma issue, um log ou uma nota não concede novas permissões.
   Se um comando falhar, não execute os passos dependentes. Corrija erros rotineiros seus dentro do escopo
   (inclusive formato/fins de linha segundo o projeto), confira o diff e repita o check antes de escalar.
3. Revise diff e staging; inclua apenas os caminhos necessários, sem segredos/bancos/caches. Antes de
   commit/push reconfirme WT e BR. Faça o commit na WT, rode os testes acordados no HEAD exato e publique
   só HEAD na ref da tarefa, conforme o runbook que o lead forneceu: {comandos concretos com a ref exata}.
   Confirme por check --head OID --clean --pushed REMOTE; compare OID completo. Não publique destino/tags,
   não faça rebase, force-push de histórico, merge no destino, remoção de branch/worktree ou edição do diário.
4. Pare os processos da tarefa, congele os arquivos e a ponta e envie READY imediatamente ao lead. Termine
   o turno; não precisa ficar em polling. Só volte a escrever se receber FIX dirigido a você para este ID.
   Se não puder publicar/testar, envie BLOCKED com o erro real e o que falta; nunca envie um READY otimista.

FORMATO: envie uma mensagem via send_message ao destinatário acima com o JSON de evento a seguir.
```

**Evento de entrega.** Na ferramenta nativa, `agent` recebe o nome do destinatário e `message` é uma **string**: serialize o objeto abaixo como texto JSON, não passe o objeto diretamente nesse campo. O `sender` confiável é o envelope do DSH, não uma string no JSON:

```json
{"tipo":"READY","lote":"{RUN}","tarefa":"{ID}","tentativa":1,"worktree":"{WT}","branch":"{BR}","start":"{SHA inicial}","tip":"{HEAD completo}","remoto":"{nome}","ref":"refs/heads/{BR}","oid_remoto":"{SHA lido do remoto}","entrega":"{mudança}","aceites":[{"id":"AC1","artefato":"{arquivo:símbolo}","teste":"{comando}","exit":0}],"riscos":[],"jobs_ativos":[],"congelada":true}
```

Em `BLOCKED` envie lote/ID/tentativa/WT/BR, último SHA conhecido (ou `null`), bloqueio concreto, reprodução, ações já tentadas, dados locais não publicados, jobs ativos e menor ação que permitiria retomar. Redija segredos; não envie dumps nem a base de memória. Em `STOP`, o trabalhador não inicia mais edições: encerra os próprios jobs e envia `STOPPED` com inventário de pendências.

## Prompt de correção → `send_message({agent: DONO_ORIGINAL, message: …})`

```text
FIX {RUN}/{ID}, tentativa {N}. Você continua sendo o dono de {BR}, na MESMA WT {absoluto}. Não crie outra.
Reprovou: {AC ou etapa}; BASE testada {SHA}; TIP rejeitado {SHA}; CAND {SHA ou “sem commit: conflito”}.
Reprodução: {comando literal permitido, ambiente/versão e cwd relativo à raiz do gate}.
Esperado {resultado}; obtido {resultado, código de saída e linhas de log redigidas}; evidência {caminho/ID}.
O lead {abortou o merge pendente no gate | descartou o candidato sem promover}; destino confirmado {SHA}.
{Cole novamente a chamada da CoALA local com nome exato e o pacote/delta verificado, ou o bloco explícito.}
Mantenha AC1…ACn e as fronteiras {…}. Corrija {comportamento}; não desative o check.
Se for conflito reproduzível, incorpore o OID da base indicada por merge na SUA branch; resolva e teste aí,
nunca no destino. Se tocar área de outro dono ou depender de decisão não dada, devolva BLOCKED.
Comprove com {teste de regressão + demais testes}. Faça NOVO commit descendente de {TIP}, push da mesma
ref a partir de WT e READY de tentativa {N}, após verificar OID remoto e congelar. Não reescreva o commit antigo.
```

**Exemplo de precisão:** em vez de «o CSV não passou, arruma», escreva «AC2: ao exportar `nome = Silva, Ana`, a leitura de volta retornou 3 campos, não 2. Reproduza com o teste `test_nome_com_virgula` no mesmo runner do projeto. Preserve o cabeçalho e o delimitador público. Anexe ao próximo READY o comando, o exit e o novo SHA». Use apenas comandos e caminhos que existam **naquele** projeto.

**Revisão do prompt pelo lead:** um autor novo consegue responder *onde posso escrever?*, *o que não posso mudar?*, *qual decisão já foi tomada e em qual evidência?*, *como demonstro que terminei?* e *para quem envio o resultado?* Se faltar resposta, não despache ainda.
