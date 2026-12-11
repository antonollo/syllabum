# ADR-004: Execução Assíncrona com `ARQ + Redis`, Registro em `job_runs` e Polling Curto no Frontend

- **Status:** Accepted
- **Data:** 2026-12-11
- **Decisores:** antonollo (Autor / Desenvolvedor Principal)
- **Relacionados:** [ADR-001](./ADR-001-modular-monolith-ports-and-adapters.md), [ADR-005](./ADR-005-server-side-session-auth-httponly-redis.md), [async-jobs/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/async-jobs/spec.md), [design.md](../../../openspec/changes/syllabum-mvp-foundation/design.md)

---

## 1. Contexto e Problema

Operações centrais do Syllabum — geração inicial da proposta (`v1`), revisão via feedback (`LOCAL`, `TARGETED`, `DEEP_RESEARCH`) e síntese da trilha aprovada — serão demoradas na Fase 2 (dezenas de segundos a alguns minutos envolvendo chamadas a LLMs, MCPs e *Deep Research*).

Mesmo na Fase 1 (com `FakeLearningEngineAdapter`), a arquitetura precisa suportar essas operações **fora do ciclo síncrono de requisição HTTP** (evitando timeouts, bloqueio do servidor FastAPI e disparos duplicados quando o usuário clica repetidamente), persistir histórico auditável do andamento e entregar visibilidade de progresso ao Frontend React. Além disso, o projeto tem objetivo explícito de aprendizado prático com **Redis** e filas assíncronas em Python.

A decisão se divide em dois eixos: **infraestrutura de fila/worker** e **mecanismo de entrega de progresso ao Frontend**.

## 2. Alternativas Consideradas

### Eixo 1 — Execução Assíncrona e Coordenação de Concorrência

#### Alternativa 1A — `ARQ + Redis` + Tabela `job_runs` (PostgreSQL) + Lock Atômico no Redis
- **Descrição:** A API FastAPI grava um `JobRun(status=QUEUED)` no PostgreSQL, adquire um lock atômico no Redis (`SET lock:{target_type}:{target_id} {job_id} NX EX <ttl>`) para impedir jobs concorrentes no mesmo alvo, enfileira a tarefa via **ARQ** (biblioteca de fila/worker 100% `asyncio` sobre Redis) e responde imediatamente `202 Accepted` com `{job_id}`. Um processo worker dedicado do ARQ executa o `LearningEnginePort`, atualiza `status` e `current_step` em `job_runs` e libera o lock em bloco `finally`.
- **Prós:**
  - Nativo em `asyncio` — integra sem atrito com FastAPI, SQLAlchemy Async e SDKs assíncronos de IA/MCP na Fase 2.
  - Arquitetura simples, enxuta e transparente para aprender como filas, TTLs e locks atômicos funcionam no Redis na prática.
  - O mesmo Redis passa a servir toda a aplicação (além do ARQ: sessões `HttpOnly` da [ADR-005](./ADR-005-server-side-session-auth-httponly-redis.md), rate limiting, locks de idempotência e, na Fase 2, cache de buscas/documentos).
  - `job_runs` no PostgreSQL garante histórico durável e consultável mesmo após expiração das chaves efêmeras do ARQ no Redis.
- **Contras / Trade-offs:**
  - Introduz Redis e um processo worker extra (`api` + `worker`) já no ambiente local de desenvolvimento.
  - Ecossistema de plugins/ferramentas de monitoramento pronto é menor que o do Celery, e exige cuidado explícito para manter `job_runs` sincronizado em caso de queda abrupta do worker.

#### Alternativa 1B — `Taskiq + Redis`
- **Descrição:** Framework moderno de filas assíncronas em Python com suporte nativo a `asyncio`, injeção de dependências no estilo FastAPI e middlewares.
- **Prós:**
  - Excelente ergonomia com FastAPI e mais flexibilidade de brokers/middlewares caso a Fase 2 exija pipelines complexos.
- **Contras / Trade-offs:**
  - Camada maior de abstração interna, reduzindo a transparência didática para entender o mecanismo bruto de fila/lock no Redis durante a Fase 1.

#### Alternativa 1C — `Celery + Redis`
- **Descrição:** Sistema distribuído de filas de tarefas tradicional e amplamente adotado no ecossistema Python.
- **Prós:**
  - Extremamente maduro, com suporte rico a *workflows* (chains, chords), retries sofisticados e ferramentas consolidadas (ex.: Flower).
- **Contras / Trade-offs:**
  - Arquitetura originalmente síncrona: misturar workers Celery com código 100% `async/await` (SQLAlchemy Async, httpx async, SDKs async de LLM/MCP) gera atrito operacional e gerenciamento manual de event loops.

#### Alternativa 1D — Fila no Próprio PostgreSQL (`SELECT ... FOR UPDATE SKIP LOCKED`)
- **Descrição:** Usar uma tabela do PostgreSQL como fila de jobs consumida por um worker Python, evitando introduzir Redis.
- **Prós:**
  - Uma peça de infraestrutura a menos e atomicidade transacional nativa entre criação de entidade e enfileiramento.
- **Contras / Trade-offs:**
  - Abre mão de usar e aprender Redis, que também atende locks efêmeros com TTL, rate limiting, sessões `HttpOnly` e cache futuro da Fase 2.

#### Alternativa 1E — `FastAPI BackgroundTasks` (In-Process)
- **Descrição:** Executar as tarefas em background no próprio processo da API FastAPI após enviar a resposta HTTP.
- **Prós:**
  - Zero infraestrutura ou processo adicional.
- **Contras / Trade-offs:**
  - Não durável: qualquer reinício ou reload do servidor mata jobs em andamento sem recuperação; além disso, compete por recursos com o processo HTTP da API.

---

### Eixo 2 — Entrega de Progresso ao Frontend

#### Alternativa 2A — Polling HTTP Curto (`GET /api/v1/jobs/{job_id}`)
- **Descrição:** O Frontend consulta `GET /api/v1/jobs/{job_id}` em intervalo curto (~1.5s–2s via TanStack Query `refetchInterval`) enquanto `status` for `QUEUED` ou `RUNNING`, parando automaticamente ao atingir `SUCCEEDED` ou `FAILED` e invalidando as queries da proposta ou trilha resultante.
- **Prós:**
  - Extremamente simples de implementar, testar e depurar sobre HTTP padrão com cookies `HttpOnly`.
  - Funciona sem conexões abertas de longa duração nem ponte de eventos entre worker e servidor HTTP.
- **Contras / Trade-offs:**
  - Pequena latência (até ~2s) entre a mudança de etapa no backend e a atualização visual na tela, além de requisições periódicas enquanto o job está ativo.

#### Alternativa 2B — Server-Sent Events (SSE) com Redis Pub/Sub
- **Descrição:** O worker publica eventos de progresso em um canal Redis Pub/Sub e um endpoint SSE da API FastAPI transmite em tempo real para o navegador.
- **Prós:**
  - Atualizações instantâneas sem requisições repetidas de polling.
- **Contras / Trade-offs:**
  - Exige coordenação extra entre processos (Redis Pub/Sub), gerenciamento de reconexão/timeout em proxies e maior complexidade de testes para um MVP que ainda não tem streaming de chat/tokens (Modo Tutor está fora do MVP).

## 3. Decisão e Justificativa

**Decisão:** Adotar **Alternativa 1A (`ARQ + Redis` + `job_runs` no PostgreSQL + lock atômico no Redis)** combinada com **Alternativa 2A (Polling HTTP curto via `GET /api/v1/jobs/{job_id}`)**.

Para um MVP cujo foco de curto prazo é aprendizado arquitetural transparente e base sólida para a Fase 2, `ARQ + Redis` evita tanto a fragilidade de `BackgroundTasks` quanto o atrito síncrono do Celery, oferecendo uma curva de entendimento muito mais limpa que Taskiq/Celery enquanto já instala o Redis para toda a plataforma. No Frontend, o Polling resolve perfeitamente o acompanhamento de etapas de jobs longos sem introduzir SSE prematuramente.

## 4. Consequências

### Positivas
- Separação clara de responsabilidades: **PostgreSQL** é *Source of Truth* durável (`job_runs` e entidades de domínio), enquanto **Redis** gerencia estado efêmero/coordenação (fila ARQ, locks `SET NX EX`, sessões e rate limit).
- Proteção contra execuções duplicadas simultâneas no mesmo briefing/proposta por lock atômico no Redis.
- Fluxo assíncrono completo já testável na Fase 1, pronto para receber jobs de minutos de duração na Fase 2 sem alterar contratos HTTP.

### Negativas e Riscos Aceitos
- **Dessincronização em crash abrupto do worker:** se o processo ARQ morrer sem executar o `finally` (ex.: `SIGKILL` / OOM), o `JobRun` pode permanecer `RUNNING` até saneamento e o lock só é liberado ao expirar seu TTL (~10m). Mitigação: definir timeout máximo no ARQ, liberar lock em `try/except/finally` e prever rotina de saneamento para jobs órfãos além do TTL.
- **Pequeno atraso visual no Polling:** aceito conscientemente no MVP em troca de simplicidade operacional.
- *Premissa assumida:* o volume de jobs simultâneos do MVP não sofre com o tráfego leve de polling a cada ~1.5s–2s por job ativo.

### Condições de Revisão
- Introdução do **Modo Tutor** ou **Modo Debugger** com streaming token-a-token de LLM (gatilho claro para adicionar SSE ou WebSockets no futuro).
- Necessidade na Fase 2 de grafos complexos de subtarefas distribuídas, dead-letter queues avançadas ou middlewares ricos de orquestração que ultrapassem o escopo enxuto do ARQ (gatilho para reavaliar Taskiq ou orquestrador dedicado de workflows).

## 5. Referências

- [specs/async-jobs/spec.md](../../../openspec/changes/syllabum-mvp-foundation/specs/async-jobs/spec.md)
- [design.md — Decisões 4, 5 e 7](../../../openspec/changes/syllabum-mvp-foundation/design.md)
- Documentação oficial do ARQ: https://arq-docs.helpmanual.io/
- Documentação oficial do Redis (`SET NX EX`): https://redis.io/docs/latest/commands/set/
