# ADR-007: Ciclo de Vida de Briefings/Propostas Versionadas, Revisão Atômica e Persistência via Hooks no Worker

- **Status:** Accepted
- **Data:** 2026-12-21
- **Decisores:** antonollo (Autor / Desenvolvedor Principal)
- **Relacionados:** [ADR-001](./ADR-001-modular-monolith-ports-and-adapters.md), [ADR-002](./ADR-002-contextual-bridge-and-section-item-curriculum.md), [ADR-003](./ADR-003-post-approval-immutability-and-sequential-section-gating.md), [ADR-004](./ADR-004-async-jobs-arq-redis-and-polling.md), [briefing-and-proposals/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/briefing-and-proposals/spec.md)

---

## 1. Contexto e Problema

Durante a implementação da Fase 4 (`briefing-and-proposals`), o domínio de planejamento do Syllabum precisou resolver três problemas arquiteturais interligados entre PostgreSQL, Redis, casos de uso Python, API REST e worker ARQ:

1. **Eixo 1 — Persistência e invariantes de propostas versionadas (`v1..vN`) e *fork*:** cada briefing evolui por múltiplas versões de ementa (`DRAFT`, `REJECTED`, `APPROVED`) antes de congelar e gerar a trilha final, além de poder originar briefings derivados (*fork*). Era necessário decidir como armazenar o payload estruturado das propostas sem rigidez prematura e como garantir invariantes críticas contra *race conditions* diretamente no PostgreSQL.
2. **Eixo 2 — Máquina de estados, atomicidade da revisão por feedback e concorrência:** o fluxo de revisão de proposta é assíncrono (enfileirado no ARQ). Se a rota HTTP já marcasse `vN` como `REJECTED` antes do worker concluir e o job falhasse, o briefing ficaria órfão sem nenhum `DRAFT` ativo. Além disso, chamadas concorrentes (ex.: enviar feedback enquanto o usuário aprova a proposta) poderiam corromper o estado do planejamento caso bloqueios fossem controlados apenas por condicionais em Python.
3. **Eixo 3 — Contrato HTTP assíncrono, semântica de *fork* parcial e persistência no worker ARQ:** os endpoints de planejamento mutam ou validam estado e enfileiram jobs na mesma requisição; o *fork* precisa diferenciar um campo omitido de um `null` explícito (ex.: limpar `additional_notes`); e o worker ARQ precisa persistir `ProposalVersion` sem acoplar o executor da fila (`worker/tasks.py`) diretamente aos serviços de aplicação.

## 2. Alternativas Consideradas

### Eixo 1 — Modelagem de `proposal_versions` e Invariantes no PostgreSQL

#### Alternativa 1A — Modelo híbrido (`Text` + `JSONB` validado por contrato) com índices únicos parciais e `CheckConstraint`s
- **Descrição:** Armazenar metadados consultáveis em colunas relacionais (`briefing_id`, `version_number`, `status`, `route_taken`, `route_rationale`, `rejection_feedback`, `project_summary`) e o corpo estruturado da ementa (`sections`, `mapped_sources`, `explicit_exclusions`) em colunas `JSONB` validadas contra `contracts.ProposalPayload`. Aplicar no PostgreSQL:
  - Índices únicos parciais (`WHERE status = 'DRAFT'` e `WHERE status = 'APPROVED'`) garantindo no máximo 1 `DRAFT` e 1 `APPROVED` por briefing, mantendo `REJECTED` ilimitado;
  - `CheckConstraint` `route_matches_version` (`v1 -> route_taken IS NULL`; `v2+ -> route_taken IS NOT NULL`);
  - Autorrelacionamento `parent_briefing_id` em `briefings` com `ON DELETE SET NULL` e `CheckConstraint` `no_self_fork`.
- **Prós:**
  - Evita criar 4+ tabelas normalizadas só para rascunhos iterativos descartáveis, mantendo normalização rígida apenas onde há execução e progresso (`learning_paths` na Fase 5).
  - Garante defesa em profundidade contra *race conditions* diretamente no motor do banco.
  - Preserva histórico auditável completo (`v1..vN`) e integridade independente de briefings derivados mesmo se o briefing original for excluído.
- **Contras / Trade-offs:**
  - Consultas analíticas profundas dentro de `sections` exigem operadores JSONB do PostgreSQL.
  - Mudanças futuras no schema de `ProposalPayload` exigem cuidado de retrocompatibilidade ao desserializar snapshots históricos.

#### Alternativa 1B — Normalização completa de propostas em tabelas filhas + validação apenas na aplicação
- **Descrição:** Criar tabelas relacionais para seções, itens planejados, fontes e exclusões de cada versão de proposta, controlando unicidade de `DRAFT`/`APPROVED` via `SELECT` + `if` em Python.
- **Prós:**
  - Consultas SQL convencionais sobre itens planejados de rascunhos.
- **Contras / Trade-offs:**
  - Complexidade relacional prematura para artefatos pré-aprovação que são lidos e gravados sempre como documento completo.
  - Vulnerável a condições de corrida (TOCTOU) caso duas requisições passem pelos `if`s simultaneamente sem restrição única no banco.

---

### Eixo 2 — Máquina de Estados Pura, Revisão Atômica e Lock Unificado

#### Alternativa 2A — *Functional Core / Imperative Shell* + transição `vN -> vN+1` atômica no worker + lock unificado em `JobTargetType.BRIEFING`
- **Descrição:** Isolar as regras puras de transição e validação em `product/domain/briefings.py` (sem I/O) e a orquestração transacional/assíncrona em `BriefingService`. Em `submit_feedback`, manter `vN` como `DRAFT` enquanto o job roda; quando o worker conclui, `persist_feedback_revision` marca `vN` como `REJECTED` (registrando `rejection_feedback`) e insere `vN+1` como `DRAFT` na **mesma transação SQL**. Todos os jobs do ciclo (`INITIAL_PROPOSAL`, `FEEDBACK_REVISION` e `SYNTHESIZE_PATH`) disputam o mesmo lock no Redis (`lock:BRIEFING:{briefing_id}`), carregando `proposal_version_id` no payload da síntese.
- **Prós:**
  - Regras de domínio 100% testáveis em memória sem banco nem Redis.
  - Falhas no worker (ex.: timeout de LLM na Fase 2) deixam `vN` intacta como `DRAFT`, liberam o lock no `finally` e permitem retentativa imediata sem estado órfão.
  - Serializa de forma atômica operações conflitantes (feedback vs. aprovação) no mesmo briefing.
- **Contras / Trade-offs:**
  - Exige coordenação cuidadosa entre transação SQL e lock no Redis em `approve_proposal` (executando `rollback()` explícito caso `JobDispatcher.dispatch` lance `JobConflictError`).
  - Bloqueia operações assíncronas simultâneas no mesmo briefing por todo o tempo de execução do job ativo (comportamento desejado para o domínio, mas exige liberação garantida do lock em `finally` e TTL de segurança).

#### Alternativa 2B — Marcar `vN` como `REJECTED` já na rota HTTP + locks separados por recurso (`BRIEFING` vs. `PROPOSAL_VERSION`)
- **Descrição:** Rejeitar `vN` sincronamente no `POST .../feedback` antes de enfileirar e usar chaves de lock distintas para revisão (`BRIEFING`) e síntese (`PROPOSAL_VERSION`).
- **Prós:**
  - Impede imediatamente novo feedback sobre `vN` sem depender do estado do job.
- **Contras / Trade-offs:**
  - Se o worker falhar antes de gravar `vN+1`, o briefing fica preso sem nenhum `DRAFT` ativo, exigindo lógica complexa de compensação/reversão.
  - Locks em chaves diferentes não impedem corrida entre um feedback em andamento e uma aprovação/síntese simultânea.

---

### Eixo 3 — Contrato HTTP `202 Accepted`, Semântica `UNSET` no *Fork* e Hooks no Worker

#### Alternativa 3A — Envelopes `202 Accepted` com `{..., job}`, `model_fields_set` no *fork* e hooks `JobResultContext` no composition root
- **Descrição:**
  - Todos os endpoints que enfileiram trabalho (`POST /briefings`, `/fork`, `/feedback`, `/approve`) retornam **`202 Accepted`** com envelope explícito contendo a chave `job: JobRunResponse` ao lado dos recursos criados/atualizados.
  - Rotas privadas filtram por `(id, user_id)` e retornam **`404 Not Found`** tanto para IDs inexistentes quanto para IDs de outros usuários (anti-enumeração).
  - `ForkBriefingRequest` usa `self.model_fields_set` (Pydantic v2) para repassar apenas os campos realmente enviados no JSON para `BriefingForkOverrides`, preservando o sentinela `UNSET` para campos omitidos e permitindo `additional_notes: null` explícito.
  - `ResultPersistHook` em `worker/tasks.py` recebe um `JobResultContext(job_id, target_type, target_id, payload, session_factory)` + resultado tipado, com os hooks padrão (`persist_initial_proposal_result`, `persist_feedback_revision_result`) registrados em `worker/settings.py:on_startup` via `ctx.setdefault(...)`.
- **Prós:**
  - Semântica HTTP correta (`202 Accepted`) e formato uniforme `response.job.id` para o hook `useJobPolling` do Frontend (Fase 6), sem round-trip extra.
  - Evita vazamento de existência de IDs entre usuários (`404` vs. `403`).
  - Permite limpar `additional_notes` no *fork* sem confundir `null` explícito com campo omitido.
  - Mantém `worker/tasks.py` desacoplado de serviços de aplicação e pronto para plugar `on_synthesize_path_result` na Fase 5, preservando facilidade de injeção de hooks em testes isolados de fila.
- **Contras / Trade-offs:**
  - `POST /briefings` retorna envelope `{briefing, job}` em vez do objeto `Briefing` plano de um CRUD síncrono tradicional.
  - Exige um pequeno método de tradução (`to_domain_overrides`) no schema de *fork* e manutenção da assinatura `JobResultContext` entre `tasks.py` e `settings.py`.

#### Alternativa 3B — Retornar `201 Created` com `active_job_id`, tratar `None` como omitido no *fork* e instanciar `BriefingService` direto em `tasks.py`
- **Descrição:** Devolver `BriefingResponse` com campo extra `active_job_id` em criação/*fork*, ignorar `None` no *fork* e acoplar `run_*_job` diretamente a `BriefingService`.
- **Prós:**
  - Menos classes de envelope HTTP e menos indireção nos handlers do worker.
- **Contras / Trade-offs:**
  - Mistura metadado efêmero de execução (`active_job_id`) no recurso de domínio e obriga uma chamada extra imediata a `GET /api/v1/jobs/{id}`.
  - Impossibilita limpar `additional_notes` em um *fork*.
  - Acopla o executor de fila diretamente a cada serviço de domínio, dificultando testes unitários isolados do lifecycle do worker.

## 3. Decisão e Justificativa

**Decisão:** Adotar conjuntamente as **Alternativas 1A, 2A e 3A**.

O conjunto fecha o ciclo completo de planejamento com coerência entre todas as camadas:
- O **PostgreSQL** assegura as invariantes estruturais de forma atômica (índices únicos parciais + `CheckConstraint`s) sem o peso de normalizar rascunhos descartáveis;
- O **domínio puro + `BriefingService` + lock único por `briefing_id`** eliminam estados órfãos em falhas do worker e corridas entre feedback e aprovação;
- A **borda HTTP (`202 Accepted` + `404` anti-enumeração + `model_fields_set`)** e os **hooks `JobResultContext` no worker** entregam previsibilidade para o Frontend e mantêm o Monólito Modular desacoplado para receber a persistência de `learning_paths` na Fase 5.

## 4. Consequências

### Positivas
- Três camadas independentes de proteção (domínio puro, lock distribuído no Redis e constraints/índices parciais no PostgreSQL) garantem integridade do planejamento mesmo sob requisições concorrentes.
- Falhas no motor de IA ou na persistência do worker nunca corrompem nem descartam o `DRAFT` atual; o job termina em `FAILED`, o lock é liberado no `finally` e o usuário pode tentar novamente.
- O histórico `v1..vN` com `rejection_feedback`, `route_taken` e `route_rationale` cria base auditável pronta para Evals e observabilidade na Fase 2.
- O padrão `JobResultContext` + `ctx.setdefault(...)` em `worker/settings.py` já define o ponto exato de extensão para a síntese da trilha na Fase 5 (`on_synthesize_path_result`).

### Negativas e Riscos Aceitos
- Evoluções incompatíveis no formato de `ProposalPayload` exigirão migração ou versionamento de payload nos snapshots JSONB gravados em `proposal_versions`.
- Em operações que atualizam colunas com `onupdate=func.now()` no SQLAlchemy Async (como `BriefingRepository.mark_approved`), é necessário atribuir `updated_at` explicitamente ou executar `refresh()` antes de serializar via Pydantic para evitar `MissingGreenlet`.
- `BriefingService.approve_proposal` executa `session.rollback()` em caso de `JobConflictError`, o que expira instâncias ORM já carregadas naquela sessão (comportamento inerente ao SQLAlchemy que precisa ser respeitado por chamadores que reutilizem a mesma sessão).

### Condições de Revisão
- Necessidade de consultas SQL frequentes ou agregações analíticas diretamente sobre itens planejados de propostas em rascunho (o que justificaria extrair tabelas relacionais ou índices GIN sobre JSONB).
- Introdução de colaboração multi-usuário sobre um mesmo briefing (o que exigiria revisar a semântica de isolamento estrito por `user_id` e a política `404` vs. `403` para papéis compartilhados).

## 5. Referências

- [ADR-003: Imutabilidade Estrutural Pós-Aprovação, Camada `item_progress` e Bloqueio Sequencial Derivado](./ADR-003-post-approval-immutability-and-sequential-section-gating.md)
- [ADR-004: Execução Assíncrona com `ARQ + Redis`, Registro em `job_runs` e Polling Curto no Frontend](./ADR-004-async-jobs-arq-redis-and-polling.md)
- [backend/src/product/domain/briefings.py](../../../backend/src/product/domain/briefings.py)
- [backend/src/product/application/briefing_service.py](../../../backend/src/product/application/briefing_service.py)
- [backend/src/product/api/routes/briefings.py](../../../backend/src/product/api/routes/briefings.py)
- [backend/src/product/infrastructure/worker/settings.py](../../../backend/src/product/infrastructure/worker/settings.py)
