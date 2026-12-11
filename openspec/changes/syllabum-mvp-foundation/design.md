# Design

## Context

O repositório encontra-se em estágio inicial (diretórios `backend/`, `frontend/` e `docs/` ainda sem código de aplicação), com stack base definida em `README.md`: **React + Vite + TypeScript + TailwindCSS + shadcn/ui** no Frontend e **Python + FastAPI + `uv` + PostgreSQL + `pytest`** no Backend — acrescida agora de **Redis** para fila assíncrona, sessões, locks e rate limiting. (Para motivação de produto e capacidades funcionais, ver `proposal.md` e `specs/*/spec.md`.)

Duas restrições estruturais moldam todo este design:
1. **Separação em duas macrofases de engenharia:** a **Fase 1 (Product Engineering — escopo desta change)** entrega domínio, persistência, autenticação, API, jobs assíncronos, frontend e testes ponta a ponta; a **Fase 2 (AI Engineering — change futura)** acopla LLMs, Structured Outputs, Function Calling, RAG, MCPs, Deep Research, Agent Orchestration, Evals e Observabilidade sem quebrar contratos da Fase 1.
2. **Desenvolvimento orientado a aprendizado (Co-implementação):** o autor está utilizando a Fase 1 para dominar na prática padrões que ainda não implementou em produção (Redis, ARQ, sessões server-side `HttpOnly`, Ports & Adapters, SQLAlchemy Async). O design privilegia transparência arquitetural sobre abstrações mágicas e estabelece regras explícitas para co-autoria humana durante o `apply`.

## Goals / Non-Goals

**Goals:**
- Estabelecer fronteiras rígidas de módulos dentro de `backend/` (`contracts/`, `product/`, `ai_engine/`) de modo que o domínio de produto desconheça detalhes internos de IA.
- Definir claramente a responsabilidade entre **PostgreSQL** (*Source of Truth* durável) e **Redis** (estado operacional efêmero com TTL: fila ARQ, sessões, locks de idempotência e contadores de rate limit).
- Permitir execução e validação ponta a ponta (Frontend <-> API <-> Redis/Worker <-> Postgres) na Fase 1 através de um `FakeLearningEngineAdapter` determinístico que respeita exatamente o mesmo contrato Pydantic exigido na Fase 2.
- Guiar a implementação em regime de **co-autoria pedagógica**, com lacunas intencionais de código para o desenvolvedor preencher e checkpoints de revisão conceitual ao final de cada fase.

**Non-Goals:**
- Integração com provedores reais de LLM, bancos vetoriais/`pgvector`, clientes MCP, scraping de documentação ou pipelines de avaliação (Fase 2).
- Streaming em tempo real via Server-Sent Events (SSE) ou WebSockets (substituído por polling HTTP curto no MVP).
- Reabertura ou migração de progresso entre versões de trilhas já aprovadas (tratado por imutabilidade estrita + *fork* de briefing).
- OAuth social, recuperação de senha por e-mail transacional ou RBAC multi-papel no MVP.

## Decisions

### 1. Topologia: Monólito Modular com Ports & Adapters (`contracts/`, `product/`, `ai_engine/`)
- **Escolha:** Manter um único projeto Python em `backend/` dividido em três pacotes com regra unidirecional de dependência:
  ```text
  backend/src/
  +-- contracts/   # Schemas Pydantic + Protocol LearningEnginePort (zero dependencia externa)
  +-- product/     # Dominio, casos de uso, rotas FastAPI, repositorios Postgres, auth, worker ARQ
  |                # -> importa contracts/, NUNCA importa internos de ai_engine/
  +-- ai_engine/   # Implementacoes de LearningEnginePort
                   # -> Fase 1: FakeLearningEngineAdapter
                   # -> Fase 2: Orquestracao real (LLM, RAG, MCP, Deep Research)
  ```
- **Alternativas consideradas:**
  - *Dois serviços físicos desde o Dia 1 (Product API + AI Engine via HTTP/fila):* isolamento físico total, porém impõe custo prematuro de rede, autenticação interna, Docker multi-API e sincronização de contratos antes de validar o domínio.
  - *Monólito acoplado com chamadas diretas nas rotas:* inviável para operações longas de Deep Research (timeouts HTTP) e mistura regras de produto com detalhes de prompt/LLM.
- **Racional:** Entrega desacoplamento formal por contrato e testabilidade determinística sem o imposto operacional de microsserviços, preservando um ponto de corte limpo caso `ai_engine/` seja extraído no futuro.

### 2. Modelo de Conteúdo e Hierarquia da Trilha: *Contextual Bridge* em `Section -> SectionItem`
- **Escolha:** Representar o currículo em duas etapas alinhadas (ementa leve na proposta `DRAFT` -> grade completa na trilha sintetizada) organizadas em torno de **Projeto Prático + Seções Ordenadas (`Section`) + Lista Ordenada Única de Itens Tipados (`SectionItem`)**:
  - Na **`ProposalVersion` (`DRAFT`)**: exibe a ementa revisável com resumo do projeto prático, fontes mapeadas, exclusões explícitas e a grade `sections -> planned_items` (`order_index`, `item_type`, `title`, `objective`), sem gerar todo o material detalhado antes da aprovação.
  - Na **`LearningPath` sintetizada**: cada `Section` (`order_index`) contém itens intercalados discriminados por `item_type`:
    - `STUDY`: ponte conceitual curta (`conceptual_bridge`) conectando teoria ao caso de uso do briefing + `item_resources` vinculados diretamente ao tópico (`INGESTED_SOURCE` para docs/repos abertos elegíveis a RAG na Fase 2; `CURATED_REFERENCE` para cursos pagos como Udemy/Rocketseat ou livros com recorte cirúrgico de seções/aulas);
    - `ACTIVITY`: exercício prático guiado de fixação com enunciado e checklist curto de verificação;
    - `MILESTONE`: entrega marco do projeto prático com critérios de pronto.
- **Alternativas consideradas:**
  - *Hierarquia grossa (`Module -> 1 bridge + Milestones + Resources soltos`):* menos tabelas, mas perde a ordem pedagógica intercalada de um curso e desvincula cada recurso do tópico exato de estudo.
  - *Tabelas separadas por tipo de item (`section_lessons`, `section_activities`, `section_milestones`):* evita colunas opcionais por tipo, mas quebra a ordenação intercalada natural (`Estudo -> Atividade -> Estudo -> Milestone`) e complica consultas e progresso.
  - *Pointer-First puro ou Content-First ("apostilão"):* descartados respectivamente por esvaziar o papel de ponte conceitual/RAG ou por gerar conteúdo prolixo e colidir com direitos autorais de cursos pagos.

### 3. Imutabilidade Estrita Pós-Aprovação, Bloqueio Sequencial Derivado e Camada `item_progress` Separada
- **Escolha:**
  - Separar fisicamente as tabelas de definição (`learning_paths`, `path_sections`, `section_items`, `item_resources`) — escritas uma única vez na síntese e nunca mutadas — da tabela mutável `item_progress` (`section_item_id`, `status: TODO | IN_PROGRESS | DONE`, `notes`, `deliverable_url`, `updated_at`). Mudanças de escopo são atendidas via *fork* em `briefings` (`parent_briefing_id`).
  - **Bloqueio sequencial derivado no Backend (sem flag `is_unlocked` persistida):** a Seção `1` está sempre `UNLOCKED`; qualquer Seção `N > 1` é calculada como `UNLOCKED` se, e somente se, 100% dos itens das seções `1..N-1` estiverem `DONE` em `item_progress`. Em `GET /learning-paths/{id}`, seções `LOCKED` retornam apenas metadados de cabeçalho (`id`, `order_index`, `title`, `item_count`, `is_locked: true`), omitindo conteúdos internos e recursos; em `PATCH /learning-paths/{id}/items/{item_id}/progress`, tentativas de mutação em seção `LOCKED` são rejeitadas (`403`/`409`).
  - **Conclusão integral:** a trilha transita `ACTIVE -> COMPLETED` somente quando **todos os itens** (`STUDY`, `ACTIVITY` e `MILESTONE`) de todas as seções estiverem em `DONE`.
- **Alternativas consideradas:**
  - *Persistir flag booleana `is_unlocked` em `path_sections`:* viola a separação entre estrutura imutável e estado de execução e cria risco de dessincronização caso um item anterior seja revertido de `DONE` para `TODO`/`IN_PROGRESS`.
  - *Bloquear seções apenas na interface React:* insuficiente, pois deixaria conteúdos e mutações de progresso expostos diretamente via API.
  - *Versionamento mutável de trilha em execução (`Path v1 -> v2`):* flexível a longo prazo, porém exige reconciliação complexa de progresso parcial e invalidação de índices RAG já ancorados.

### 4. Execução Assíncrona: `ARQ + Redis` + Persistência de Negócio em `job_runs` (PostgreSQL)
- **Escolha:** Adotar **ARQ** como fila/worker `asyncio` nativo sobre **Redis**, mantendo uma tabela `job_runs` no **PostgreSQL** como registro durável e auditável do ciclo de vida (`QUEUED -> RUNNING -> SUCCEEDED | FAILED`, `job_type`, `target_type`, `target_id`, `current_step`, `result_id`, `error_message`) e protegendo disparos concorrentes com lock atômico no Redis (`SET lock:{target_type}:{target_id} {job_id} NX EX <ttl>`).
- **Alternativas consideradas:**
  - *FastAPI `BackgroundTasks` in-process:* zero processo extra, mas perde jobs em andamento a cada reload/reinício da API e compete com o event loop HTTP.
  - *Worker sobre fila no próprio PostgreSQL (`SKIP LOCKED`):* evita Redis, mas abre mão de exercitar e aproveitar Redis para locks, rate limiting, sessões e cache futuro da Fase 2.
  - *Celery + Redis:* maduro, porém síncrono por origem — gera atrito desnecessário com código 100% `async/await` (FastAPI, SQLAlchemy Async e SDKs async de IA/MCP).
  - *Taskiq + Redis:* excelente integração com FastAPI e middlewares, mas com camada maior de abstração; ARQ foi preferido pela simplicidade e transparência didática sobre o funcionamento da fila no Redis.

### 5. Entrega de Progresso ao Frontend: Polling Curto (`GET /api/v1/jobs/{job_id}`)
- **Escolha:** O Frontend consulta `GET /api/v1/jobs/{job_id}` em intervalo curto (~1.5s–2s via TanStack Query `refetchInterval`) enquanto `status` for `QUEUED` ou `RUNNING`, encerrando automaticamente ao atingir `SUCCEEDED` ou `FAILED` e invalidando a query do recurso resultante (`ProposalVersion` ou `LearningPath`).
- **Alternativas consideradas:**
  - *Server-Sent Events (SSE):* UX instantânea, porém exige coordenação extra entre processo worker e processo HTTP (Redis Pub/Sub) e lógica de reconexão desnecessária para um MVP sem chat streaming.

### 6. Autenticação: Sessão Server-Side em Cookie `HttpOnly` + Redis + Argon2id
- **Escolha:**
  - Senhas hasheadas com **Argon2id** (`pwdlib[argon2]`) na tabela `users` do PostgreSQL.
  - Sessões armazenadas no Redis em `session:{token_hash} -> JSON({user_id, created_at, expires_at})` com TTL (ex.: 7 dias), enviando o token opaco (`secrets.token_urlsafe(32)`) em cookie `HttpOnly; SameSite=Lax` (`Secure=True` fora de localhost).
  - Proteção complementar contra CSRF em métodos mutáveis (`POST`, `PATCH`, `PUT`, `DELETE`) validando `Origin`/`Referer` contra origens permitidas além de `SameSite=Lax`.
  - Rate limiting no Redis por janela fixa/deslizante (`ratelimit:auth:{ip_or_email}`) com TTL automático.
- **Alternativas consideradas:**
  - *JWT Access + Refresh Token:* útil para clientes não-web, mas exige rotação de refresh token e coordenação de `401` concorrentes no React sem ganho real para uma SPA web que já dispõe de Redis.
  - *Auth-Ready com usuário local padrão:* economizaria escopo, mas foi descartada deliberadamente para consolidar o produto multi-usuário e praticar sessões com Redis desde o MVP.

### 7. Divisão de Estado (PostgreSQL vs. Redis) e Superfície de API

```text
PostgreSQL (Source of Truth)                  Redis (Efemero / Coordenacao)
----------------------------                  -----------------------------
users                                         session:{sha256(token)}     (TTL 7d)
briefings (incl. parent_briefing_id)          lock:{target}:{id}          (TTL ~10m)
proposal_versions (v1..vN, route_taken,       ratelimit:auth:{key}        (TTL ~1m-15m)
  ementa sections->items / JSONB estruturado) arq:queue / arq:job:*       (gerenciado pelo ARQ)
learning_paths (imutavel na estrutura)
path_sections / section_items / item_resources
item_progress (mutavel por SectionItem)
job_runs (historico e estado consultavel)
```

Superfície principal REST (`/api/v1`):
- `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`
- `POST /briefings` (cria briefing + enfileira proposta `v1` -> `202` ou briefing + `active_job_id`), `GET /briefings`, `GET /briefings/{id}`, `POST /briefings/{id}/fork`
- `GET /briefings/{id}/proposals`, `POST /briefings/{id}/proposals/{version}/feedback` (`202 {job_id}`), `POST /briefings/{id}/proposals/{version}/approve` (`202 {job_id}`)
- `GET /learning-paths`, `GET /learning-paths/{id}` (omissão automática de detalhes em seções `LOCKED`), `POST /learning-paths/{id}/archive`
- `PATCH /learning-paths/{id}/items/{item_id}/progress` (permitido apenas para itens em seções `UNLOCKED` de trilhas `ACTIVE`)
- `GET /jobs/{job_id}`

### 8. Protocolo Operacional de Co-Implementação, Checkpoints e Fonte da Verdade Visual
Durante a fase de implementação (`openspec-apply-change`), o agente DEVE seguir três diretrizes operacionais:
1. **Lacunas Intencionais Guiadas (*Guided Code Gaps*):** O agente prepara andaimes, tipagens, configurações repetitivas e esqueletos de testes, mas **deixa propositalmente em aberto** (com assinatura tipada, docstring do contrato esperado e `TODO(human)` claro) ao menos 1–2 peças centrais por fase para o desenvolvedor implementar — por exemplo: lógica de sessão/lock/rate-limit no Redis, validação de invariantes de estado de `ProposalVersion`/`LearningPath`, cálculo derivado de bloqueio sequencial de seções, handler do worker ARQ com liberação de lock em `finally`, e hook de polling no React — revisando o código escrito pelo desenvolvedor em seguida.
2. **Checkpoint de Perguntas ao Final de Cada Fase:** Nenhuma fase de `tasks.md` é considerada encerrada apenas com testes verdes; o último item de cada fase exige que o agente formule perguntas direcionadas de arquitetura, trade-offs e funcionamento interno sobre o que acabou de ser construído, validando o entendimento antes de avançar para a próxima fase.
3. **Separação entre Fonte da Verdade Visual e de Domínio no Frontend:** Os protótipos desenvolvidos no **Figma** (inspecionados via plugin MCP do Figma e opcionalmente indexados por rota em `docs/prototypes/README.md`) são a **Fonte da Verdade visual** (layout, tokens, componentes e hierarquia de tela), enquanto as especificações OpenSpec (`specs/` e `design.md`) são a **Fonte da Verdade comportamental e de domínio** (contratos REST, estados de polling, imutabilidade e bloqueio sequencial de seções).

## Risks / Trade-offs

- **[Dessincronização entre fila Redis (ARQ) e `job_runs` no Postgres se o worker cair abruptamente]** → *Mitigação:* Gravar `JobRun(QUEUED)` antes de enfileirar no ARQ; atualizar estado e liberar `lock:{target}:{id}` em bloco `try/except/finally` no worker; definir timeout máximo no ARQ e rotina de saneamento para jobs `RUNNING` órfãos além do TTL.
- **[Exposição a CSRF por uso de cookies `HttpOnly`]** → *Mitigação:* Configurar `SameSite=Lax`, CORS restrito com `allow_origins` explícito (nunca `*` com `allow_credentials=True`) e middleware/dependência de verificação de `Origin` em métodos de escrita.
- **[Erosão das fronteiras do Monólito Modular ao longo do tempo]** → *Mitigação:* Proibir qualquer import de `ai_engine` dentro de `product/domain` (apenas a camada de composição/DI injeta a implementação concreta de `LearningEnginePort`) e cobrir essa regra com teste automatizado de arquitetura/imports.
- **[Sobrecarga cognitiva por múltiplas tecnologias novas na mesma fase (Redis, ARQ, Sessões `HttpOnly`, SQLAlchemy Async)]** → *Mitigação:* Fatiar `tasks.md` em fases incrementais pequenas, praticar co-implementação focalizada nas partes de maior valor didático e realizar checkpoints de perguntas ao fim de cada fase antes de acumular novas camadas.
