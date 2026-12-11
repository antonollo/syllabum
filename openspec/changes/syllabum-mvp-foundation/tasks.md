# Tasks

> **Diretriz Obrigatória de Execução (`apply`) — Co-implementação e Aprendizado Ativo:**
> Este projeto é um laboratório prático de arquitetura. Durante a implementação destas tarefas:
> 1. **O agente NÃO deve codar tudo sozinho:** nas tarefas marcadas com `[CO-IMPL]`, o agente prepara a estrutura ao redor (tipos, contratos, wiring e testes) e deixa **lacunas intencionais (`TODO(human)`)** bem documentadas nas funções centrais para o desenvolvedor implementar e receber code review técnico.
> 2. **Checkpoints de Revisão (`[CHECKPOINT]`):** ao final de cada fase, o agente prepara uma série de perguntas conceituais e arquiteturais sobre as decisões e tecnologias aplicadas naquela etapa; a tarefa de checkpoint só é marcada como concluída (`[x]`) após o desenvolvedor responder e consolidar o entendimento.

## 1. Infraestrutura Local e Fundação do Monólito Modular

- [x] 1.1 Configurar `docker-compose.yml` com PostgreSQL e Redis (com healthchecks e volumes locais) e arquivos `.env.example`, verificando que ambos os serviços sobem saudáveis com `docker compose up -d`
- [x] 1.2 Inicializar o projeto Python com `uv` em `backend/` (`pyproject.toml`, FastAPI, SQLAlchemy Async, Alembic, Pydantic Settings, `arq`, `redis`, `pwdlib[argon2]`, `pytest`, `httpx`) estruturado em `src/contracts/`, `src/product/` e `src/ai_engine/`, verificando `uv run pytest` em rota `/health`
- [x] 1.3 `[CO-IMPL]` Configurar fábrica de sessões SQLAlchemy Async, Alembic e cliente Redis — deixando `TODO(human)` para o desenvolvedor implementar a verificação de conectividade/ciclo de vida do Redis e o teste automatizado que proíbe imports de `ai_engine` dentro de `product/domain` — verificando aprovação na suíte `pytest`
- [x] 1.4 `[CHECKPOINT]` Preparar e conduzir bateria de perguntas sobre a Fase 1 (papel de `contracts/` no Monólito Modular, pool async do Postgres vs. cliente Redis e isolamento de camadas), marcando concluído após validação das respostas

## 2. Autenticação Server-Side com Sessões `HttpOnly` e Redis (`user-auth`)

- [ ] 2.1 Criar modelo `users` com migração Alembic, utilitário de hash Argon2id e repositório de usuários, verificando `alembic upgrade head` e testes unitários de hash e rejeição de e-mail duplicado
- [ ] 2.2 `[CO-IMPL]` Estruturar o gerenciador de sessões e o rate limiter no Redis — deixando `TODO(human)` para o desenvolvedor implementar a persistência/leitura/revogação de `session:{token_hash}` com TTL e o contador de rate limit (`INCR` + `EXPIRE`) — verificando com testes de integração contra o Redis
- [ ] 2.3 Implementar endpoints `/api/v1/auth/register`, `/login`, `/logout` e `/me` com cookie `HttpOnly; SameSite=Lax`, validação de `Origin` contra CSRF e dependência `get_current_user`, verificando com `pytest` todos os cenários de `specs/user-auth/spec.md`
- [ ] 2.4 `[CHECKPOINT]` Preparar e conduzir bateria de perguntas sobre a Fase 2 (cookies `HttpOnly` vs. `localStorage`, XSS vs. CSRF, revogação via `DEL`/TTL no Redis vs. JWT stateless), marcando concluído após validação das respostas

## 3. Contratos `LearningEnginePort`, Fila ARQ + Redis e `FakeAdapter` (`async-jobs`)

- [ ] 3.1 Implementar em `src/contracts/` os schemas Pydantic estritos (entrada de Briefing, ementa de Proposta `sections -> planned_items` com exclusões explícitas, rotas de Feedback e trilha sintetizada `Section -> SectionItem[STUDY | ACTIVITY | MILESTONE]` no modelo *Contextual Bridge*) e o `Protocol` `LearningEnginePort`, verificando validação de contratos com testes unitários
- [ ] 3.2 Criar modelo e migração `job_runs` no PostgreSQL e implementar `FakeLearningEngineAdapter` determinístico em `src/ai_engine/` cobrindo geração inicial, as 3 rotas de feedback (`LOCAL`, `TARGETED`, `DEEP_RESEARCH`) e síntese, verificando com testes de contrato
- [ ] 3.3 `[CO-IMPL]` Configurar `JobDispatcher`, worker `ARQ` e endpoint `GET /api/v1/jobs/{job_id}` — deixando `TODO(human)` para o desenvolvedor implementar o lock atômico de concorrência no Redis (`SET NX EX`), a atualização de `current_step`/`status` do `JobRun` e a liberação garantida do lock em `finally` — verificando todos os cenários de `specs/async-jobs/spec.md` via `pytest`
- [ ] 3.4 `[CHECKPOINT]` Preparar e conduzir bateria de perguntas sobre a Fase 3 (funcionamento do worker ARQ, consistência entre estado efêmero no Redis e `job_runs` no Postgres, locks atômicos `SET NX EX` e substituição futura do `FakeAdapter`), marcando concluído após validação das respostas

## 4. Domínio de Briefings e Propostas Versionadas (`briefing-and-proposals`)

- [ ] 4.1 Criar modelos e migrações de `briefings` (incluindo `parent_briefing_id` para *fork*) e `proposal_versions` (`v1..vN`, status `DRAFT | REJECTED | APPROVED`, `route_taken`, ementa estruturada de seções e itens planejados `STUDY | ACTIVITY | MILESTONE`, resumo do projeto, fontes e exclusões explícitas), verificando constraints no PostgreSQL
- [ ] 4.2 `[CO-IMPL]` Estruturar casos de uso de criação de briefing, revisão com feedback, aprovação e *fork* — deixando `TODO(human)` para o desenvolvedor implementar as invariantes da máquina de estados (transição `DRAFT -> REJECTED` ao criar `vN+1`, bloqueio de alterações pós-`APPROVED` e clonagem limpa no *fork*) — verificando com testes unitários de domínio
- [ ] 4.3 Expor endpoints REST de briefings e propostas (`/api/v1/briefings`, detalhe, *fork*, listagem de versões, envio de feedback `202` e aprovação `202`) com isolamento estrito por `user_id`, verificando todos os cenários de `specs/briefing-and-proposals/spec.md` via `pytest`
- [ ] 4.4 `[CHECKPOINT]` Preparar e conduzir bateria de perguntas sobre a Fase 4 (máquina de estados do planejamento, auditoria de `ProposalVersion`, roteamento inteligente de feedback e fronteira de imutabilidade), marcando concluído após validação das respostas

## 5. Síntese *Contextual Bridge*, Imutabilidade, Bloqueio Sequencial e Execução (`learning-paths`)

- [ ] 5.1 Criar modelos e migrações de `learning_paths`, `path_sections`, `section_items` (`STUDY | ACTIVITY | MILESTONE`) e `item_resources` (`INGESTED_SOURCE` vs. `CURATED_REFERENCE`) separados fisicamente de `item_progress`, integrando a gravação ao handler ARQ de síntese e verificando persistência e ordenação via testes
- [ ] 5.2 `[CO-IMPL]` Implementar casos de uso e endpoints de consulta/arquivamento de trilhas e atualização de progresso (`PATCH /api/v1/learning-paths/{id}/items/{item_id}/progress`) — deixando `TODO(human)` para o desenvolvedor implementar o cálculo derivado de bloqueio sequencial de seções (`UNLOCKED` vs. `LOCKED` na leitura e escrita), a garantia de imutabilidade estrutural, o bloqueio em trilhas `ARCHIVED` e a transição `ACTIVE -> COMPLETED` somente ao concluir 100% dos itens — verificando todos os cenários de `specs/learning-paths/spec.md` via `pytest`
- [ ] 5.3 Documentar em `backend/README.md` a arquitetura modular, variáveis de ambiente e comandos para rodar Postgres/Redis, migrações, API FastAPI, Worker ARQ e testes, verificando que todos os comandos documentados funcionam
- [ ] 5.4 `[CHECKPOINT]` Preparar e conduzir bateria de perguntas sobre a Fase 5 (separação entre snapshot imutável e `item_progress`, bloqueio sequencial derivado vs. flag persistida, itens polimórficos `SectionItem` e preparação de `INGESTED_SOURCE` vs. `CURATED_REFERENCE` para o RAG da Fase 2), marcando concluído após validação das respostas

## 6. Frontend Web — Sessão, Planejamento com Polling e Execução Sequencial (`frontend/`)

- [ ] 6.1 Inicializar SPA em `frontend/` (React + Vite + TypeScript + TailwindCSS + shadcn/ui + React Router + TanStack Query), cliente HTTP com `credentials: 'include'` e telas/guardas de Cadastro, Login e Logout alinhadas aos protótipos do Figma / `docs/prototypes/`, verificando testes de fluxo autenticado
- [ ] 6.2 `[CO-IMPL]` Construir telas de Briefing estruturado, acompanhamento de Job e revisão/aprovação de ementa `ProposalVersion` (accordion de seções e itens planejados, histórico de versões, exclusões explícitas, envio de feedback e *fork*, seguindo o layout do Figma) — deixando `TODO(human)` para o desenvolvedor implementar o hook `useJobPolling` com parada automática em `SUCCEEDED | FAILED` e invalidação de queries — verificando com testes automatizados no Frontend
- [ ] 6.3 Construir o workspace de execução da Trilha Congelada seguindo os protótipos do Figma (navegação por seções `UNLOCKED`/`LOCKED`, itens `STUDY` com *Contextual Bridge* e distinção visual entre fontes abertas e cursos pagos curados, itens `ACTIVITY`/`MILESTONE` com checklist/notas/link de entrega e ação de arquivar) e documentar execução em `frontend/README.md`, verificando build limpo de produção e testes de UI
- [ ] 6.4 `[CHECKPOINT]` Preparar e conduzir bateria de perguntas sobre a Fase 6 (CORS com `credentials: 'include'`, trade-offs de Polling com TanStack Query vs. SSE, sincronização entre Fonte da Verdade visual no Figma e invariantes de domínio no Backend), marcando concluído após validação das respostas

## 7. Verificação Integrada Ponta a Ponta do MVP (Fase 1)

- [ ] 7.1 Executar validação integrada ponta a ponta com todos os processos ativos (Postgres, Redis, FastAPI, Worker ARQ e Frontend) percorrendo `Cadastro/Login -> Briefing -> Proposta v1 -> Feedback v2 -> Aprovação -> Síntese -> Execução sequencial de Seções e Itens (validando bloqueio e desbloqueio progressivo até COMPLETED) -> Fork`, verificando suíte completa de testes verde
- [ ] 7.2 `[CHECKPOINT FINAL]` Conduzir revisão arquitetural integradora de toda a Fase 1 (Product Engineering) e revisar os pontos exatos de plug-in da Fase 2 (`LearningEnginePort` em `src/ai_engine/`), marcando concluído após validação final pelo desenvolvedor

## Workflow follow-up

- Sincronizar ou arquivar a change `syllabum-mvp-foundation` no OpenSpec após todas as tarefas e checkpoints de revisão da Fase 1 serem concluídos.
- Iniciar exploração dedicada da Fase 2 (AI Engineering: LLMs, Structured Outputs, Function Calling, RAG, MCPs, Deep Research, Agent Orchestration, Evals e Observabilidade).
