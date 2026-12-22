# Architecture Decision Records (ADRs) — Syllabum

Este diretório registra as decisões arquiteturais relevantes do **Syllabum**, seguindo um protocolo de quatro pilares (**Contexto e Problema**, **Alternativas Consideradas**, **Decisão e Justificativa**, **Consequências e Condições de Revisão**).

## Índice de Decisões

| ID | Título | Status | Data | Foco Principal |
| :--- | :--- | :--- | :--- | :--- |
| [ADR-001](./ADR-001-modular-monolith-ports-and-adapters.md) | Topologia em Monólito Modular com Ports & Adapters (`contracts/`, `product/`, `ai_engine/`) | `Accepted` | 2026-12-11 | Fronteira entre Fase 1 (Product) e Fase 2 (AI Engineering) |
| [ADR-002](./ADR-002-contextual-bridge-and-section-item-curriculum.md) | Modelo de Conteúdo *Contextual Bridge* e Hierarquia `Section -> SectionItem` | `Accepted` | 2026-12-11 | Curadoria `INGESTED_SOURCE` vs. `CURATED_REFERENCE` e grade estilo curso |
| [ADR-003](./ADR-003-post-approval-immutability-and-sequential-section-gating.md) | Imutabilidade Estrutural Pós-Aprovação, Camada `item_progress` e Bloqueio Sequencial Derivado | `Accepted` | 2026-12-11 | Snapshot imutável, *fork* de briefing e desbloqueio sequencial no backend |
| [ADR-004](./ADR-004-async-jobs-arq-redis-and-polling.md) | Execução Assíncrona com `ARQ + Redis`, Registro em `job_runs` e Polling Curto no Frontend | `Accepted` | 2026-12-11 | Fila `asyncio`, locks atômicos no Redis e progresso via polling |
| [ADR-005](./ADR-005-server-side-session-auth-httponly-redis.md) | Autenticação Completa no MVP com Sessões Server-Side (`HttpOnly` + Redis) e Argon2id | `Accepted` | 2026-12-11 | Sessões no Redis, proteção XSS/CSRF e rate limiting |
| [ADR-006](./ADR-006-backend-packaging-and-infra-lifecycle.md) | Empacotamento `src/` com Hatchling e Ciclo de Vida Explícito de Infraestrutura (`lifespan` + Factories) | `Accepted` | 2026-12-11 | Pools async no `lifespan` (`app.state`) e pacotes editáveis em `src/` |
| [ADR-007](./ADR-007-briefing-proposals-lifecycle-and-worker-persistence.md) | Ciclo de Vida de Briefings/Propostas Versionadas, Revisão Atômica e Persistência via Hooks no Worker | `Accepted` | 2026-12-21 | Constraints JSONB/parciais, revisão atômica `vN -> vN+1`, lock unificado e hooks ARQ |

## Convenções

- **Numeração:** sequencial com zero à esquerda (`ADR-001`, `ADR-002`, ...) e slug em `kebab-case`.
- **Ciclo de status:** `Proposed` → `Accepted` → `Superseded by ADR-XXX` ou `Deprecated`.
- **Imutabilidade histórica:** decisões antigas não são reescritas para apagar histórico; quando substituídas, recebem status `Superseded by ADR-XXX` apontando para a nova ADR.
- **Relação com OpenSpec:** as ADRs explicam o **porquê** arquitetural durável de cada escolha; os contratos comportamentais e tarefas incrementais de cada ciclo vivem em `openspec/`.
