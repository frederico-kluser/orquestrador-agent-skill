# Orquestrador de tarefas para DeepSeek Harness

Entregue uma lista de tarefas; o DSH dá uma worktree e um subagente a cada tarefa independente. O primeiro a terminar dispara a validação. Se uma mudança só falhar quando combinada com outra, o lead devolve a reprodução **ao autor original** sem rebobinar a branch de destino. Ao final, cada tarefa aparece como feita ou cancelada, com os testes e o que foi preservado.

**A lista não é imutável:** durante a execução, envie mais tarefas. O lead normaliza os IDs novos, recalcula dependências, **cria na hora as worktrees e dispara novos subagentes** para o que é elegível, e põe o resto na fila — tudo na mesma pool e no mesmo diário. O relatório final separa as entradas dinâmicas.

### Usar

Nesta pasta há uma [entrada de catálogo local](.dsh/skills/orquestrador-agent-skill.md) que carrega a [skill canônica](SKILL.md). **Não é instalação global.** Para usar em outro repositório com o provedor padrão do DSH, copie o bundle (`SKILL.md`, `scripts/`, `references/` e `assets/`) para `.dsh/skills/orquestrador-agent-skill/` **daquele projeto**, ou registre a pasta deste bundle em uma raiz de skills já adotada por você. O arquivo de entrada local `.dsh/skills/orquestrador-agent-skill.md` deste repositório é só um atalho para a cópia de desenvolvimento; não o instale sozinho. Se o nome não aparecer, confirme que a sessão está no projeto e que o provedor de skills de filesystem está ativo.

Se recebeu o **ZIP**, extraia sua pasta `orquestrador-agent-skill/` diretamente dentro de `.dsh/skills/` do projeto que receberá as tarefas. Não crie uma segunda pasta intermediária. No DSH, procure `/orquestrador-agent-skill` e envie a lista.

```text
/orquestrador-agent-skill
Destino: branch local integracao. Remoto das tarefas: origin. Paralelismo: 2.
Autorizo criar, publicar e apagar só as branches temporárias deste lote depois do aceite.
Não publique o destino. Rode os testes de integração previstos no projeto.
1. Corrigir a leitura de CSV com vírgula dentro de aspas; cobrir a regressão.
2. Adicionar a opção --version sem alterar os demais argumentos da CLI.
3. Documentar o comportamento do CSV (depende de 1).
```

O exemplo é um **pedido**, não uma lista que será executada ao instalar. Substitua os itens, o remoto, a branch, o modo de integração e os aceites pelos do seu projeto. O orquestrador não precisa de Tavily para executar lotes. Precisa de Git com suporte a worktrees e às opções do guardião, Python 3.10+ sem pacotes externos, um remoto autorizado e um preset do DSH que ofereça filhos locais continuáveis, mensagens e shell. Não requer plugin novo nem daemon.

Depois de o lote começar, basta mandar outra mensagem com os itens novos — por exemplo «Adicione: 4. criar `--strict` com teste de regressão». O lead cria worktree/branch, dispara um subagente novo e registra a entrada na pool, sem parar os autores que já estão trabalhando.

| Para… | Abra |
|---|---|
| Ver o procedimento que o agente segue | [Instruções principais](SKILL.md) |
| Entender como uma falha volta ao mesmo subagente e como entra a CoALA | [Prompts de despacho e correção](references/prompts.md) |
| Operar o Git e entender quando parar sem apagar | [Runbook e guardas](references/git.md) |
| Retomar ou fechar um lote interrompido | [Diário e estados](references/estado.md) · [Modelo de relatório](assets/relatorio.md) |
| Auditar as decisões e seus limites | [Dossiê de pesquisa](references/pesquisa.md) |
| Conferir o que realmente foi testado | [Resultados de validação](references/validacao.md) |

### Verificar sem tocar num projeto real

```console
python -B tests/test_fluxo.py -v
python scripts/wt.py --help
```

A suíte completa cria muitos processos Git. Para uma checagem curta de identidade (sem substituir a suíte), rode `python -B tests/test_fluxo.py FluxoGit.test_check_exige_raiz_exata_mesmo_repo_branch_e_sha -v`.

A [suíte offline](tests/test_fluxo.py) cria repositórios e um remoto **bare local** num diretório temporário. Exercita Git e o [guardião](scripts/wt.py), não um provedor de CI hospedado. A coordenação dos agentes é feita pelas ferramentas nativas do DSH; o guardião verifica identidade/estado, cria o commit candidato e faz promoção *fast-forward* local **somente quando chamado pelo lead**. Ele não executa testes do projeto nem apaga branches por conta própria.
