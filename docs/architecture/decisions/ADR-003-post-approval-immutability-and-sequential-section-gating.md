# ADR-003: Imutabilidade Estrutural Pós-Aprovação, Camada `item_progress` e Bloqueio Sequencial Derivado de Seções

- **Status:** Accepted
- **Data:** 2026-12-11
- **Decisores:** antonollo (Autor / Desenvolvedor Principal)
- **Relacionados:** [ADR-002](./ADR-002-contextual-bridge-and-section-item-curriculum.md), [briefing-and-proposals/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/briefing-and-proposals/spec.md), [learning-paths/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/learning-paths/spec.md), [design.md](../../../openspec/changes/syllabum-mvp-foundation/design.md)

---

## 1. Contexto e Problema

No Syllabum, existe uma fronteira clara de produto: **a trilha só pode ser editada durante a fase de planejamento** (`ProposalVersion v1..vN`), antes da aprovação humana. Depois de aprovada e sintetizada, o aluno passa para a execução do projeto prático, percorrendo as seções em ordem sequencial sem poder pular para a seção seguinte antes de concluir todos os itens da seção anterior.

Esse modelo impõe dois problemas de design de domínio e banco de dados:
1. **Como lidar com mudanças de rumo após a aprovação** sem corromper o progresso já registrado pelo usuário nem exigir reconciliação complexa entre versões estruturais (e, na Fase 2, índices RAG já ancorados)?
2. **Onde e como impor o bloqueio sequencial de seções** (Seção `N` bloqueada até 100% da Seção `N-1` estar `DONE`) garantindo consistência mesmo se um item for revertido ou se a API for chamada diretamente fora da UI?

## 2. Alternativas Consideradas

### Eixo 1 — Ciclo de Vida Estrutural Pós-Aprovação

#### Alternativa 1A — Imutabilidade Estrutural Estrita + `item_progress` Separado + *Fork* de Briefing
- **Descrição:** As tabelas de definição da trilha (`learning_paths`, `path_sections`, `section_items`, `item_resources`) são gravadas uma única vez durante a síntese e nunca mutadas estruturalmente. Todo estado mutável do aluno vive na tabela separada `item_progress` (`status: TODO | IN_PROGRESS | DONE`, `notes`, `deliverable_url`, `updated_at`), e o ciclo de vida operacional da trilha é `ACTIVE | COMPLETED | ARCHIVED` (atingindo `COMPLETED` apenas quando 100% dos itens de todas as seções estão em `DONE`). Se o aluno mudar de objetivo ou stack no meio do caminho, ele arquiva a trilha atual e dispara um **fork do briefing** (`parent_briefing_id`), iniciando um novo planejamento limpo.
- **Prós:**
  - Modelo de dados previsível, auditável e livre de estados inconsistentes de progresso órfão.
  - Simplifica drasticamente o MVP e protege a ancoragem documental/RAG da Fase 2 contra invalidações em cadeia.
  - Preserva o histórico integral das entregas e anotações do usuário em trilhas arquivadas ou concluídas.
- **Contras / Trade-offs:**
  - Menos flexível quando o aluno quer apenas ajustar um pequeno detalhe no meio da execução — exige criar um *fork* e iniciar nova trilha (perdendo continuidade direta de progresso na trilha anterior).

#### Alternativa 1B — Versionamento Mutável de Trilha em Execução (`Path v1 -> v2`)
- **Descrição:** Permitir reabrir uma trilha já sintetizada, editar seções/itens gerando uma nova versão estrutural da trilha e migrar o progresso parcial do aluno da `v1` para a `v2`.
- **Prós:**
  - Melhor ergonomia a longo prazo para adaptações incrementais no meio do percurso sem descartar o progresso já feito.
- **Contras / Trade-offs:**
  - Exige regras complexas de diff e reconciliação de progresso (o que fazer com um item já concluído que foi removido, dividido ou reordenado?) e de reindexação de contexto na Fase 2.
  - Complexidade desproporcional para validar o fluxo central no MVP.

---

### Eixo 2 — Implementação do Bloqueio Sequencial de Seções

#### Alternativa 2A — Estado Derivado no Backend a partir de `item_progress` (Sem Flag Persistida)
- **Descrição:** Nenhuma coluna mutável `is_unlocked` é gravada em `path_sections`. O domínio calcula dinamicamente:
  - A Seção `1` está sempre `UNLOCKED`.
  - A Seção `N` (`N > 1`) está `UNLOCKED` se, e somente se, **100% dos itens das seções `1..N-1`** estiverem com `status == DONE` em `item_progress`.
  - Na leitura (`GET /api/v1/learning-paths/{id}`), seções `LOCKED` retornam apenas metadados de cabeçalho (`id`, `order_index`, `title`, `item_count`, `is_locked: true`), omitindo pontes conceituais, instruções, critérios e recursos.
  - Na escrita (`PATCH /api/v1/learning-paths/{id}/items/{item_id}/progress`), mutações em itens de seção `LOCKED` são rejeitadas pela API (`403`/`409`).
  - Se o usuário reverter um item de uma seção anterior de `DONE` para `TODO`/`IN_PROGRESS`, as seções posteriores voltam automaticamente a `LOCKED` até a seção anterior voltar a 100% `DONE` (sem apagar progresso já salvo no banco).
- **Prós:**
  - Impossível haver dessincronização entre `item_progress` e o estado de bloqueio das seções.
  - Preserva 100% a imutabilidade da tabela `path_sections`.
  - Garante enforcement real no servidor, independente do cliente/UI.
- **Contras / Trade-offs:**
  - Exige carregar o mapa de `item_progress` das seções anteriores em cada consulta de detalhe da trilha ou mutação de progresso (custo trivial para o número típico de seções/itens de um curso, mas precisa de consulta limpa sem N+1).

#### Alternativa 2B — Coluna Mutável `is_unlocked` em `path_sections`
- **Descrição:** Armazenar um booleano `is_unlocked` na tabela de seções e atualizá-lo via código de aplicação ou trigger toda vez que o progresso muda.
- **Prós:**
  - Leitura direta do estado de desbloqueio sem agregação sobre itens anteriores.
- **Contras / Trade-offs:**
  - Quebra a separação física entre snapshot imutável (`path_sections`) e estado mutável (`item_progress`).
  - Introduz risco de dessincronização em atualizações concorrentes ou reversões de `DONE -> TODO`.

#### Alternativa 2C — Bloqueio Apenas no Frontend (UI)
- **Descrição:** A API retorna toda a trilha desbloqueada e apenas o React esconde ou desabilita cliques nas seções seguintes.
- **Prós:**
  - Implementação trivial no backend.
- **Contras / Trade-offs:**
  - Não garante a regra de negócio: qualquer requisição direta à API acessa conteúdo bloqueado e registra progresso fora de ordem.

## 3. Decisão e Justificativa

**Decisão:** Adotar **Alternativa 1A (Imutabilidade Estrutural Estrita + `item_progress` + *Fork* de Briefing)** combinada com **Alternativa 2A (Bloqueio Sequencial Derivado no Backend)**.

Embora a Alternativa 1B seja atraente para a evolução de longo prazo do produto, a Alternativa 1A mantém o MVP enxuto, elimina migrações complexas de progresso e preserva a semântica forte de aprovação humana como contrato de escopo. Já a Alternativa 2A garante que a regra de progressão sequencial seja fonte de verdade real no backend sem sujar as tabelas imutáveis com flags redundantes.

## 4. Consequências

### Positivas
- Separação física cristalina entre dados imutáveis (`learning_paths`, `path_sections`, `section_items`, `item_resources`) e estado de execução (`item_progress`).
- Zero risco de inconsistência no estado `LOCKED`/`UNLOCKED` das seções mesmo com reversão de itens.
- Regra de conclusão da trilha (`ACTIVE -> COMPLETED` somente quando 100% de todos os itens estiverem `DONE`) calculada sobre a mesma fonte única (`item_progress`).

### Negativas e Riscos Aceitos
- Correções de escopo após a síntese exigem arquivar a trilha atual e criar um *fork* de briefing — dívida de UX conscientemente aceita para o MVP.
- As queries de leitura e atualização de progresso precisam carregar seções/itens/progresso da trilha em consultas bem indexadas (evitando padrão N+1).

### Condições de Revisão
- Feedback recorrente de usuários demonstrando forte atrito em precisar criar *fork* para ajustes pequenos em trilhas longas já em andamento (gatilho para estudar a Alternativa 1B pós-MVP).
- Introdução futura de modo "trilha livre / não linear" opcional por preferência do aluno (onde o bloqueio sequencial passaria a ser configurável por trilha).

## 5. Referências

- [specs/learning-paths/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/learning-paths/spec.md)
- [specs/briefing-and-proposals/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/briefing-and-proposals/spec.md)
- [design.md — Decisão 3](../../../openspec/changes/syllabum-mvp-foundation/design.md)
