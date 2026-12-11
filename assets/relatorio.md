# Relatório do lote {RUN}

**Resultado:** {N} tarefas recebidas = {F} feitas + {C} canceladas. **Destino:** {repo, branch, modo: integrado localmente ou publicado}. SHA inicial `{OID}` → final `{OID}`. Diário: {local de recuperação}. Memória: {skill local consultada ou contexto explícito usado; limitação, se houver}.

## Feitas — em ordem de integração

| Ordem | ID e entrega observável | Autor e tentativa aceita | TIP publicado da tarefa | Destino aceito (SHA / PR/MR) | Testes do merge e evidência | Limpeza WT / ref local / remota / gate |
|---|---|---|---|---|---|---|
| {1} | {ID: resultado} | {nome DSH; nº} | {OID} | {OID, link se houver} | {comando: exit; recibo} | {estado dos quatro recursos} |

## Canceladas — nenhuma delas conta como entrega

| ID | Bloqueio concreto / dependência | Autor, tentativas e último diagnóstico | O que foi preservado (WT, ref, SHA, rascunho, jobs) | O que permite retomar |
|---|---|---|---|---|
| {ID} | {motivo} | {nome ou não despachada; evidência} | {locais e estado, ou não criado} | {decisão, acesso ou correção} |

## Entradas dinâmicas — adicionadas durante a execução

| Ordem `rN` / mensagem | IDs novos | Como entraram (dependências recalculadas) | Disparo (imediato ou fila) | Resultado |
|---|---|---|---|---|
| {r1, data/hora} | {IDs} | {independentes / após T0x / renomeados por colisão} | {subagentes nomes / posição na fila} | {feita, cancelada com motivo, pendente de quê} |

## Verificação e pendências

- Baseline e validação final: {comandos, SHAs, saídas e checks do provedor, se exigidos}. Diferencie testes do trabalhador dos testes de integração; declare testes não executados e o efeito disso.
- Correções: {ID, falha, destinatário do FIX, nova tentativa e resultado}. Incidentes pós-publicação: {se houver}.
- Recursos residuais e quem pode liberá-los: {lista exata, por que não foram removidos, status do lock}. Não chame limpeza parcial de concluída.
- Publicação do destino: {confirmada por … / não solicitada / bloqueada por …}. Não confundir com o push temporário da branch da tarefa.

Se uma seção não tiver itens, escreva «Nenhuma». Remova as linhas-modelo; não deixe variáveis nem invente comandos ou URLs no relatório entregue.
