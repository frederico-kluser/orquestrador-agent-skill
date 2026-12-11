# Diário do lead, mensagens e retomada

O diário responde a três perguntas depois de uma interrupção: **quem é o autor, que SHA foi testado e qual efeito já ocorreu?** Use um diretório local de controle do lote, persistente, privado e fora das worktrees descartáveis, por exemplo `orquestrador-runs/<RUN>` sob o `git-common-dir` verificado. Não versionar, publicar nem colocar ali credenciais, dumps da memória ou logs brutos sensíveis. Se esse diretório não for permitido, combine um caminho de controle autorizado. Somente o lead escreve nele.

## Registro mínimo

- **Cabeçalho:** `run_id`, sessão/árvore do lead, caminho canônico do repo/common-dir, modo (local/protegido), nome e impressão digital do remoto, destino, SHA inicial, localização do lock, testes de baseline, concorrência, orçamento de correções e IDs originais.
- **Por tarefa:** texto/aceites, dependências, escopo, nome **completo** do autor devolvido pelo DSH, WT/branch reservadas, prova de ausência antes da criação, SHA inicial, memória usada ou pacote alternativo, tentativa esperada e último OID publicado. Salve o briefing ou um ponteiro local para ele.
- **Entradas dinâmicas:** uma linha `tipo=adicao` por mensagem do usuário, com `ordem=rN`, texto original, IDs novos/renomeados por colisão, dependências recalculadas contra o estado atual, concorrência vigente e quem foi disparado na hora vs. quem ficou na fila. A tarefa adicionada usa os mesmos campos da tarefa inicial e entra na pool; o cabeçalho registra `total_entradas` atualizado.
- **Por gate:** número de chegada, evento e autor reais, `BASE/TIP/CAND`, caminho do gate, aceites e resultados (comando/exit/ambiente/evidência), feedback e destinatário, identidade do destino antes/depois, PR/checks se aplicáveis. Conserve a história das tentativas, inclusive falhas.
- **No fecho:** estado terminal, motivo e condição de desbloqueio se cancelada; estado individual de WT, ref local, ref remota e gate (`removido`, `já ausente confirmado`, `preservado`, `não criado`, `pendente`); caminho/SHA de recuperação. O diário não é removido com as branches.

Uma implementação simples é um cabeçalho JSON e **um evento JSON por linha** num log append-only. Para cada efeito externo, grave primeiro a *intenção* e depois a *observação*. Um arquivo de snapshot é opcional; se usado, escreva uma cópia completa temporária e substitua atomicamente. Linha final interrompida não prova que uma operação terminou: preserve-a para diagnóstico e reconcilie com Git/DSH/servidor antes de continuar. `todo_write`, se disponível, é só a visão resumida para o usuário.

## Estados e autoridade

| Estado | Evento aceito | Próximo estado e dono da decisão |
|---|---|---|
| `PENDENTE` | Dependências feitas, recursos reservados e autor confirmado | `EM_EXECUCAO`, lead |
| `EM_EXECUCAO` ou `EM_CORRECAO` | `READY` válido **do dono** para a tentativa esperada | `PRONTA`, lead atribui sequência de chegada |
| `PRONTA` | É o primeiro item elegível na fila e o gate está livre | `EM_VALIDACAO`, só o lead |
| `EM_VALIDACAO` | Falha reproduzível ou conflito; gate desfeito/isolado | `EM_CORRECAO`, lead incrementa tentativa e usa `send_message` ao dono original |
| `EM_VALIDACAO` | Base mudou sem mudança do TIP | `PRONTA` para novo candidato; preservar tentativa do worker e registrar nova geração do gate |
| `EM_VALIDACAO` | Aceites verdes **e** promoção confirmada no destino acordado | `FEITA`, lead; limpeza é uma dimensão separada |
| Qualquer não terminal | `BLOCKED`, recusa de política ou dependência impossível | `BLOQUEADA`, lead registra causa e ação possível |
| `BLOQUEADA` | Causa resolvida antes do encerramento | Voltar à etapa apropriada com o mesmo autor (ou despachar se ainda não havia autor); revalidar evidências |
| `BLOQUEADA` | Sem saída autorizada ou tentativas sem progresso | `CANCELADA`, lead registra `STOP`/parada e preservação; dependentes obrigatórios são reavaliados |

Itens adicionados durante a execução entram por `tipo=adicao` e passam pelos mesmos estados; `rN` é só a ordem de chegada da entrada, não a prioridade. Se a concorrência está cheia, o item fica `PENDENTE` e é disparado quando um slot abre; se um ID novo colide, o original fica e o novo ganha sufixo, com aviso ao usuário. Não reabra `FEITA`/`CANCELADA` por admissão: um pedido para refazer é tarefa nova (`ID-2`), com dependência explícita do resultado antigo.

Use a chave de idempotência `(run_id, tarefa, tentativa, tipo, tip)` junto ao remetente real. Dois avisos idênticos (mensagem e notificação de término) geram **um** evento. Um segundo `READY` com OID diferente para a mesma tentativa é divergência a investigar, não sobrescrita. Só o lead abre nova tentativa. Um `READY` tardio de item cancelado/feito não o reabre. Não use o relógio dos filhos, posição da tarefa na lista, status `inactive` ou SHA lexicográfico para ordenar. Se dois chegam no mesmo lote de mensagens, use a ordem observada pelo lead e registre o desempate por ID se necessário.

**Encerramento de verdade:** `READY` declara «não escrevo mais, nenhum job ativo, aguardando decisão»; não é aceite. `send_message` confirma entrega à caixa, não execução. Jobs longos têm ID e resultado; não os deixe escrever em uma WT que vai sumir. Na aceitação envie `ACCEPTED` com SHA do destino e instrução «não escreva nem limpe»; em cancelamento peça `STOPPED`. Se um autor desaparecer sem confirmar que parou, preserve os recursos, não finja ter matado processos. Recurso preservado não impede o relatório, desde que sua situação esteja explícita.

## Após interrupção

1. Confira que é o mesmo repositório, lote, lock e árvore de sessão; reabra o diário. Use `list_agents` para localizar o **mesmo** nome completo. `inactive` não é resultado; se necessário, peça reconciliação por `send_message`. Uma nova árvore DSH pode **não** alcançar aquele filho. Não crie um homônimo para fingir continuidade.
2. Releia worktrees/refs locais, OID remoto exato, candidato e destino/PR. Se a promoção ocorreu depois da intenção mas antes do registro, confirme pertencimento e recibo dos testes; finalize a linha, **não** faça outro merge. Se já publicado mas sem recibo de testes, trate como incidente de reconciliação, valide o resultado existente; não conte como feito sem evidência e não reverta automaticamente.
3. Se há candidato não promovido e não há recibo confiável para aquele `BASE/TIP/CAND`, reconstrua/reteste em gate próprio. Um conflito ou estado sujo desconhecido deve ser preservado. Se uma remoção já ocorreu, confirme ausência; nunca reutilize o nome e apague de novo às cegas. Em perda definitiva do autor, cancele o item documentando o que ficou preservado.
4. Retome a primeira tarefa elegível. Ao fim, confronte todos os IDs e remanescentes; solte **só** o lock pertencente a esta sessão/lote, após confirmar que não haverá mais mutações e que não há outro titular. Se ainda houver escritor não confirmado, deixe a reserva com justificativa no relatório, em vez de habilitar outro lote concorrente.

**Exemplo de ordem:** T01 e T02 partem de `B0`; T03 depende de T01. T02 envia `READY` primeiro, passa e promove `B0 → B1`. O merge de T01 sobre `B1` falha no teste: o destino continua em `B1`, o lead envia `FIX` ao dono de T01 e pode testar outras prontas. Somente depois de aceitar a nova ponta de T01 libera T03. Se T01 for cancelada, T03 aparece como «cancelada por dependência de T01», não desaparece da contagem.
