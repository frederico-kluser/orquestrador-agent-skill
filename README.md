# orquestrador-agent-skill

[![CI](https://github.com/frederico-kluser/orquestrador-agent-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/frederico-kluser/orquestrador-agent-skill/actions/workflows/ci.yml)
[![tests](https://github.com/frederico-kluser/orquestrador-agent-skill/actions/workflows/tests.yml/badge.svg)](https://github.com/frederico-kluser/orquestrador-agent-skill/actions/workflows/tests.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/frederico-kluser/orquestrador-agent-skill/badge)](https://scorecard.dev/viewer/?uri=github.com/frederico-kluser/orquestrador-agent-skill)
[![Release](https://img.shields.io/github/v/release/frederico-kluser/orquestrador-agent-skill?sort=semver)](https://github.com/frederico-kluser/orquestrador-agent-skill/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](https://www.python.org/)
[![DeepSeek Harness](https://img.shields.io/badge/DeepSeek%20Harness-skill-5b4bff.svg)](https://github.com/deepseek-ai/deepseek-harness)
[![Conventional Commits](https://img.shields.io/badge/Conventional%20Commits-1.0.0-fa6673.svg)](https://www.conventionalcommits.org/)

Uma **skill para o DeepSeek Harness (DSH)** que recebe uma lista de tarefas e executa cada uma
numa *worktree* Git própria, com um subagente próprio, commit e push dentro dessa worktree.
O agente principal (*lead*) valida a integração antes de tocar no destino, devolve falhas
**ao mesmo autor** e no fim entrega um relatório com o que foi feito e o que foi cancelado.

A lista **não é congelada**: pode acrescentar tarefas a meio da execução. O lead cria na hora
mais *worktrees* e subagentes e acrescenta-os à mesma *pool*.

> Estado: alpha. O protocolo é testado com Git 2.53, Python 3.12 e DSH `0.2.3-alpha.3`.
> É uma skill, não um serviço: não instala daemons, não abre portas e não fala com a rede
> para coordenar agentes.

## Porquê

Agentes de código a mexerem todos no mesmo checkout produzem três falhas previsíveis:

1. **Índice e *stash* partilhados** — um `git add` de um agente apanha alterações de outro.
2. **“Passa na minha branch”** — cada tarefa passa sozinha e falha quando combinada com a anterior.
3. **Retrabalho cego** — a falha da integração volta como “tenta outra vez”, sem o contexto nem o
   histórico de quem escreveu o código.

O orquestrador resolve isso com isolamento por *worktree*, **merge real testado em área privada**
antes de promover, e **correção no mesmo subagente continuável**, com o diagnóstico da integração.

## Como funciona

```
 lista inicial ─┐
                ├─▶ pool do lead ──▶ subagente + worktree por tarefa
 tarefa nova ───┘                     │  desenvolve · testa · commit · push
                                      ▼
                               READY (SHA publicado)
                                      │
                       lead: valida autor/ref/SHA/fronteira
                                      │
                   gate privado: merge BASE×TIP → CAND → testes
                        │ verde                          │ vermelho/conflito
                        ▼                                ▼
             promove exatamente CAND              descarta o candidato
             limpa branch/worktree                FIX ao MESMO autor
                        │                          (mesma WT, novo commit)
                        ▼                                │
                     FEITA ◀── novo READY ───────────────┘
```

- **Um ID, um subagente, uma *branch*, uma *worktree*.** Desenvolvimento, correções, testes do
  trabalhador, commit e push acontecem **dentro** dela.
- **Prontidão, não ordem da lista.** O primeiro `READY` válido é o primeiro a ser testado; os
  outros trabalhadores continuam.
- **Promoção condicional.** O candidato testado é promovido por *fast-forward* conferido; um
  destino que avançou ou um arquivo ignorado em colisão bloqueiam — nada é apagado para “passar”.
- **Falha volta ao autor.** O lead envia `FIX` com `BASE`, `TIP`, comando, esperado/obtido.
  O subagente corrige na mesma *worktree*, faz novo commit e novo push; o lead retesta.
- **Cancelamento honesto.** Bloqueio sem saída autorizada → `CANCELADA` com motivo, condição
  de desbloqueio e material preservado. Dependentes obrigatórios caem com o mesmo registo.
- **Relatório final.** `total = feitas + canceladas`, separando entradas dinâmicas, correções,
  testes executados, limpeza e o que ficou por publicar.

## Adicionar tarefas durante a execução

Mande uma mensagem normal com os itens novos (texto, checklist ou ficheiro):

```text
Adicione ao lote:
4. Criar --strict com teste de regressão.
5. Atualizar o guia (depende de 4).
```

O lead, na mesma passada:

1. normaliza `ID | resultado | aceite | depende de | área` e resolve colisões de ID;
2. recalcula dependências **contra o estado atual** (feita, em execução, cancelada);
3. reserva e cria já *branch*/*worktree* do que é elegível e **dispara os novos subagentes**;
4. acrescenta tudo à *pool* e ao diário (`tipo=adicao`, ordem `rN`);
5. põe na fila o que excede a concorrência ou conflita com escrita em curso — e diz a posição.

Trabalho em curso não reinicia; `FEITA` não reabre; um pedido para refazer é tarefa nova.

## Instalação

O projeto é uma pasta de skill. Escolha **uma** forma:

**A. Pelo Git (recomendado para acompanhar versões)**

```bash
git clone https://github.com/frederico-kluser/orquestrador-agent-skill.git \
  ~/.dsh/skills/orquestrador-agent-skill
```

**B. Para um projeto específico** — copie a pasta para `.dsh/skills/orquestrador-agent-skill/`
do repositório que vai receber as tarefas (ou extraia o `dist/orquestrador-agent-skill.zip`
diretamente em `.dsh/skills/`). O DSH descobre a skill por `.dsh/skills`, `.agents/skills` ou
pelo *root* de utilizador.

Abra uma sessão do DSH no repositório e confirme que `/orquestrador-agent-skill` aparece.
O ficheiro de entrada desta pasta (`.dsh/skills/orquestrador-agent-skill.md`) é um atalho local
de desenvolvimento — não o copie sozinho.

### Requisitos

| Requisito | Detalhe |
|---|---|
| DeepSeek Harness | com `subagent` local continuável, `send_message`, `list_agents` e shell com `workdir` |
| Git | com *worktrees*; o guardião usa `--force-with-lease`, `--no-overwrite-ignore`, `worktree list --porcelain -z` |
| Python | 3.10+ (só biblioteca padrão) para o [guardião](scripts/wt.py) |
| Remoto | um remoto já configurado e autorizado para as *branches* das tarefas |

O orquestrador **não precisa** de Tavily, de *plugins* novos, de base de dados ou de daemon.

## Uso

```text
/orquestrador-agent-skill
Destino: branch local integracao. Remoto das tarefas: origin. Paralelismo: 3.
Autorizo criar, publicar e apagar as branches temporárias deste lote após o aceite.
Não publique o destino. Teste de integração: python -m unittest discover -s tests
1. Corrigir a leitura de CSV com vírgula dentro de aspas; cobrir a regressão.
2. Adicionar a opção --version sem alterar os outros argumentos.
3. Documentar o CSV (depende de 1).
```

- **Push da tarefa** publica a *branch* temporária no remoto acordado.
- **Publicar o destino** é outro modo: local *fast-forward* num checkout exclusivo **ou**
  PR/MR/fila com checks sobre a combinação vigente. Sem autorização, o destino fica local e o
  relatório diz isso.
- A memória **CoALA local do projeto** é consultada quando existe; sem ela, o prompt leva um
  pacote de contexto explícito (decisões, ficheiros, comandos, limites).

## O que é verificado (e o que não é)

- **Testes offline**: `python -B tests/test_fluxo.py -v` cria repositórios e um remoto *bare* local
  em diretório temporário e exercita o guardião real: ordem de prontidão, falha de integração,
  `FIX` no mesmo autor, conflito abortado só no *gate*, ficheiro ignorado em colisão, *lease*
  desatualizada, `pushurl` divergente, limpeza condicionada.
- **Ensaio com DSH real**: subagentes reais, mensagens reais, *pool* dinâmica e promoção local
  documentadas em [references/validacao.md](references/validacao.md).
- **Não** é *sandbox*: *worktree* separa arquivos, não permissões, segredos, portas ou bases.
  Desfazer um candidato não desfaz efeitos externos de um teste. PR hospedado, CI de terceiros e
  recuperação após queda do *host* são caminhos do protocolo, não promessas testadas.

## Estrutura

```text
SKILL.md                     procedimento do lead (fonte única)
.dsh/skills/…                entrada local do catálogo deste repositório
references/prompts.md        briefing do trabalhador, evento READY/BLOCKED, prompt de FIX, CoALA
references/git.md            runbook de worktrees, candidate, promoção e limpeza
references/estado.md         diário, pool, admissão dinâmica e retomada
references/pesquisa.md       dossiê Tavily (decisões e fontes)
references/validacao.md      evidência do que foi testado
assets/relatorio.md          modelo do relatório final
scripts/wt.py                guardião Git (check · candidate · promote)
tests/test_fluxo.py          suíte offline de integração
```

## Desenvolvimento

```bash
git clone https://github.com/frederico-kluser/orquestrador-agent-skill.git
cd orquestrador-agent-skill
python -B tests/test_fluxo.py -v          # suíte completa (alguns minutos)
python -B scripts/wt.py --help
```

A suíte não precisa de rede nem de GitHub. Antes de abrir PR: `bash scripts/oss-doctor.sh`
(instalação da skill **opensource-project**) e as regras de [CONTRIBUTING.md](CONTRIBUTING.md).

## Segurança

Encontrou um problema? Siga [SECURITY.md](SECURITY.md) — não abra *issue* pública. O guardião
nunca imprime URLs de remoto nem mensagens de Git cruas, e a skill proíbe segredos em prompts,
diário ou commits.

## Contribuir

PRs são bem-vindos: commits Convencionais, *branch* `<tipo>/<slug>`, PR com checks verdes e
*squash merge*. Veja [CONTRIBUTING.md](CONTRIBUTING.md) e o
[Código de Conduta](CODE_OF_CONDUCT.md).

## Licença

[MIT](LICENSE) © 2026 Frederico Kluser.

## Fontes e créditos

O desenho foi informado por documentação primária do Git (`git-worktree`, `git-merge`,
`git-push`, `git-update-ref`, `git-ls-remote`), pelo contrato do `dsh-tool-subagent-control` e
pela engenharia pública da Anthropic sobre sistemas multiagente. O dossiê com todas as fontes,
limites e verificação adversarial está em [references/pesquisa.md](references/pesquisa.md).
