# Validação da skill · 11 de dezembro de 2026

Há duas provas diferentes: a suíte que qualquer pessoa pode repetir sem DSH e o ensaio com mensagens **reais** entre o lead e os filhos. Nenhuma delas usou credenciais de hospedagem ou publicou uma branch de projeto do usuário. Ambiente: DSH `0.2.3-alpha.3`, Git `2.53.0.windows.3`, Python `3.12.10`, Windows.

## Relatório de um lote real de teste

**Lote `orq-dsh-e2e-964zqjyv`: 4 tarefas = 2 feitas + 2 canceladas.** Repositório descartável com remoto bare no disco local; sem CoALA nessa fixture, os prompts levaram o contrato de desenvolvimento completo. O comando de aceite `python -B check.py` exigia que o produto dos dois fatores não ultrapassasse 10. Cada autor começou com o fator do colega igual a 1.

| Ordem / ID | Dono DSH | Evidência observada | Resultado |
|---|---|---|---|
| 1 · A | `ensaio-a` | Commit e push na WT A: `6780ed04`. Candidato `ed442f0b`: produto 4, exit 0. | **Feita**; promovida localmente. |
| 2 · B | `ensaio-b` | TIP `b14675e9` passou **sozinho** (produto 4). Merge `3beee594` com A deu **16**, exit 1. A ref de destino permaneceu em `ed442f0b`. | Não aceita na primeira tentativa; gate descartado, branch e WT B preservadas. |
| 2 · B, correção | **O mesmo `ensaio-b`** | Recebeu `FIX` por `send_message`, fez novo commit/push `6c23867b` sem reescrever o anterior. Candidato `239c9bcd`: produto **8**, exit 0. | **Feita** na tentativa 2; promovida localmente. |
| C | `ensaio-c` | A tabela de calibração obrigatória não existia. Autor confirmou `BLOCKED` e `STOPPED`, sem mudança, job, commit ou push. | **Cancelada**; WT sem dados novos e ref local removidas, ref remota nunca criada. Para retomar, fornecer a tabela real. |
| D | Não despachada | Dependia obrigatoriamente do laudo de C. | **Cancelada por dependência**, sem branch nem worktree. |

**Recibo:** destino inicial `b6f1b50b00e045a355a57dde1ea50f306e0bfb5a`; aceite A `ed442f0b13b6f6e06f0b370c90f39e90c9f2dccf`; aceite B `239c9bcdc0444781563d2776b27d8196c03965ac`. O push foi das **branches das tarefas**, não da branch de destino. As refs temporárias de A e B foram apagadas com o OID esperado, e as worktrees e gates de ambas foram removidos. A validação mostrou também uma falha no próprio runbook: dar à reserva cooperativa o sufixo `.lock` fazia o guardião interpretá-la como trava do Git. A promoção parou sem mover o destino. O nome da reserva foi corrigido, e o lead reconferiu **o mesmo candidato** antes de aceitar A, sem pular a proteção.

## O que pode ser repetido offline

**Resultado final: 9 de 9 testes passaram**, exit 0 (`Ran 9 tests in 740.244s`, `OK`). Comando: `python -B -m unittest discover -s tests -p test_fluxo.py -v`. A execução recebeu variáveis Git externas propositalmente inválidas para confirmar que a fixture não depende da configuração do usuário.

Na raiz do pacote, execute `python -B tests/test_fluxo.py -v`. A [suíte](../tests/test_fluxo.py) invoca o [mesmo guardião usado pela skill](../scripts/wt.py) em repositórios temporários, com home e configuração separados e transporte Git limitado a `file`. Ela verifica o conteúdo, os pais dos commits e o estado das refs; não decide sucesso só pela saída da ferramenta.

- T02 entrega antes de T01. T01 passa sozinha mas falha sobre a nova base; o candidato rejeitado não chega ao destino. Novo commit na mesma WT/branch permite a promoção. Enquanto isso, uma tarefa bloqueada mantém ponta e rascunho ignorado.
- São exercitadas recusas por worktree/repositório/branch/HEAD incorretos, índice ou diretório sujos, gate não destacado, base obsoleta e candidato com pais trocados. Conflito pode ser abortado **só no gate**.
- Um arquivo ignorado privado sobrevive à colisão no gate e no destino. Uma ponta remota avançada por outro clone sobrevive à tentativa de limpeza com lease antiga; a tarefa já integrada não é contada duas vezes. Um `pushurl` divergente não serve como confirmação de publicação.

## Ensaio com a memória do projeto

Uma segunda fixture temporária recebeu uma instalação CoALA de teste com `--no-register`; não se registrou memória no perfil DSH nem no projeto do usuário. O lead leu a **skill local real**, executou `map` e `recall` e recuperou a nota de decisão `decisao-calibracao` com o ponteiro para o arquivo do limite. A nova worktree continha as instruções versionadas, mas não o SQLite ignorado. O caso demonstra por que o prompt precisa levar tanto o nome da skill quanto um pacote já recuperado pelo lead; não é necessário compartilhar/copiar bancos. Esta prova exercita a recuperação local em disco, não simula uma chamada de catálogo inexistente.

## Limites

O catálogo do DSH deste projeto descobriu e carregou `/orquestrador-agent-skill`. PR/MR hospedado, CI real de terceiros, backend externo e retomada após queda do host **não** fizeram parte dos testes. O protocolo não promete sandbox de processos nem rollback de efeitos externos.
