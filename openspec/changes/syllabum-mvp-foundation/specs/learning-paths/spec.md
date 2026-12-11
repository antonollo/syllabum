# Spec Delta

## Purpose

Define a síntese de trilhas de aprendizado orientadas a projetos no modelo *Contextual Bridge* estruturadas em seções e itens ordenados (`STUDY`, `ACTIVITY`, `MILESTONE`), a invariante de imutabilidade estrutural pós-aprovação, o bloqueio sequencial de seções e o acompanhamento mutável de progresso item a item.

## ADDED Requirements

### Requirement: Contextual Bridge learning path synthesis
A partir de uma proposta aprovada, o sistema MUST sintetizar uma trilha contendo a especificação do projeto prático e seções ordenadas (`Section`), cada uma composta por uma sequência ordenada única de itens tipados (`STUDY`, `ACTIVITY` e `MILESTONE`), com pontes conceituais curtas e recursos `INGESTED_SOURCE` ou `CURATED_REFERENCE` nos itens `STUDY` e critérios objetivos nos itens `ACTIVITY` e `MILESTONE`.

#### Scenario: Synthesized path organizes sections into interleaved typed items
- **WHEN** a síntese de uma proposta aprovada é concluída
- **THEN** o sistema disponibiliza a trilha em status `ACTIVE` preservando a ordem das seções e a sequência intercalada de itens `STUDY`, `ACTIVITY` e `MILESTONE` de cada seção

#### Scenario: Study items distinguish open ingested sources from curated paid references
- **WHEN** a síntese de uma proposta aprovada contendo documentações abertas e cursos pagos é concluída
- **THEN** cada item `STUDY` expõe sua ponte conceitual ancorada nas `INGESTED_SOURCE` correspondentes e referencia recortes específicos de seções ou aulas nas `CURATED_REFERENCE`

### Requirement: Post-approval structural immutability
Uma vez sintetizada, o sistema MUST impedir qualquer alteração estrutural nas seções, na ordem ou tipo dos itens, nas pontes conceituais, nos enunciados, nos critérios de pronto, na especificação do projeto ou nos recursos vinculados da trilha.

#### Scenario: Attempt to mutate frozen learning path structure
- **WHEN** uma requisição tenta adicionar, remover, reordenar ou editar seções, itens ou recursos de uma trilha sintetizada
- **THEN** o sistema rejeita a modificação preservando integralmente o snapshot aprovado

### Requirement: Sequential section unlock gating
O sistema MUST disponibilizar inicialmente apenas a primeira seção da trilha sintetizada como desbloqueada (`UNLOCKED`) e SHALL manter qualquer seção subsequente bloqueada (`LOCKED`) enquanto houver ao menos um item não concluído (`status != DONE`) em qualquer seção anterior, omitindo o conteúdo detalhado dos itens de seções bloqueadas nas consultas e rejeitando atualizações de progresso em itens pertencentes a seções bloqueadas.

#### Scenario: Subsequent section locked while previous section has pending items
- **WHEN** o usuário consulta uma trilha cuja seção 1 ainda possui itens em `TODO` ou `IN_PROGRESS` ou tenta atualizar o progresso de um item da seção 2
- **THEN** a consulta retorna a seção 2 marcada como `LOCKED` apenas com seus metadados de cabeçalho (sem expor pontes conceituais, instruções, critérios ou recursos internos) e qualquer tentativa de atualizar progresso na seção 2 é rejeitada

#### Scenario: Completing all items of a section unlocks the next section
- **WHEN** o usuário marca como `DONE` o último item pendente da seção `N` (estando todas as seções `1..N` integralmente em `DONE`)
- **THEN** a seção `N+1` passa automaticamente ao estado `UNLOCKED`, liberando a leitura de seus itens e o registro de progresso

#### Scenario: Reverting an item in an earlier section re-locks subsequent sections
- **WHEN** o usuário altera um item de uma seção anterior de `DONE` de volta para `TODO` ou `IN_PROGRESS`
- **THEN** todas as seções posteriores voltam a ser tratadas como `LOCKED` para leitura de conteúdo detalhado e novas mutações de progresso até que a seção anterior volte a ter todos os seus itens em `DONE`

### Requirement: Mutable item execution progress
O sistema SHALL permitir que o usuário proprietário atualize o progresso de execução (`TODO`, `IN_PROGRESS`, `DONE`) e registre anotações pessoais em qualquer item pertencente a uma seção desbloqueada (`UNLOCKED`), além de anexar links de entregáveis ou repositórios em itens `ACTIVITY` e `MILESTONE`, mantendo esse estado em uma camada separada da estrutura congelada.

#### Scenario: User updates item progress and deliverable link in unlocked section
- **WHEN** o usuário marca um item `ACTIVITY` ou `MILESTONE` de uma seção desbloqueada como `DONE` informando anotações e a URL do código desenvolvido
- **THEN** o sistema persiste o progresso atualizado do item sem alterar a definição estrutural original da trilha

### Requirement: Learning path lifecycle transitions
O sistema SHALL gerenciar o ciclo de vida operacional da trilha entre os estados `ACTIVE`, `COMPLETED` e `ARCHIVED`, exigindo a conclusão de todos os itens de todas as seções para a transição a `COMPLETED`.

#### Scenario: Completing every item across all sections marks path completed
- **WHEN** todos os itens (`STUDY`, `ACTIVITY` e `MILESTONE`) de todas as seções de uma trilha `ACTIVE` alcançam o estado `DONE`
- **THEN** o sistema registra a trilha como `COMPLETED` mantendo todo o seu conteúdo e histórico de progresso acessíveis para consulta

#### Scenario: Partial completion does not complete the path
- **WHEN** todos os itens `MILESTONE` estão em `DONE`, mas ainda resta ao menos um item `STUDY` ou `ACTIVITY` em `TODO` ou `IN_PROGRESS`
- **THEN** o sistema mantém a trilha em estado `ACTIVE`

#### Scenario: Archiving an active learning path
- **WHEN** o usuário opta por arquivar uma trilha `ACTIVE` (por exemplo, ao mudar de objetivo e criar um *fork* de briefing)
- **THEN** o sistema altera o status da trilha para `ARCHIVED` impedindo novas atualizações de progresso até eventual consulta histórica
