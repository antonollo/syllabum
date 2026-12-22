# Syllabum — Backend (`syllabum-backend`)

Backend do MVP do **Syllabum** construído em **Python 3.12+**, **FastAPI**, **SQLAlchemy 2.0 Async (`asyncpg`)**, **Alembic**, **Redis 7** e **ARQ**, organizado como um **Monólito Modular** com fronteira explícita *Ports & Adapters* entre Engenharia de Produto (Fase 1) e Engenharia de IA (Fase 2).

---

## 1. Arquitetura do Monólito Modular (`src/` layout)

O pacote utiliza `src/` layout empacotado com `hatchling` e gerenciado por `uv`, dividido em três raízes de primeiro nível:

```text
backend/
├── alembic.ini
├── migrations/                  # Migrações versionadas do PostgreSQL (Alembic async)
├── pyproject.toml
├── src/
│   ├── contracts/               # Fronteira compartilhada (Pydantic frozen + LearningEnginePort)
│   ├── product/                 # Fase 1 — Engenharia de Produto
│   │   ├── domain/              # Regras de negócio puras, máquinas de estados e invariantes
│   │   ├── application/         # Casos de uso (AuthService, BriefingService, LearningPathService)
│   │   ├── infrastructure/      # Adaptadores concretos (SQLAlchemy ORM, Redis, locks Lua, ARQ worker)
│   │   └── api/                 # Rotas FastAPI (/api/v1/*), schemas HTTP, DI e middleware CSRF
│   └── ai_engine/               # Fase 2 — Motor de IA (atualmente FakeLearningEngineAdapter determinístico)
└── tests/                       # Suíte unitária, arquitetural (AST) e integração real (Postgres + Redis + ARQ)
```

### Invariantes Arquiteturais Principais

1. **Isolamento estrito entre Produto e IA (`test_architecture.py`)**:
   - `contracts/` não importa `product`, `ai_engine` nem bibliotecas de infraestrutura;
   - `product/domain/` é proibido (verificado via parsing `ast` em `pytest`) de importar qualquer módulo de `ai_engine`;
   - A substituição futura do `FakeLearningEngineAdapter` pelo pipeline real de LLMs/RAG ocorre exclusivamente no *composition root* do worker (`product/infrastructure/worker/settings.py`).
2. **Sessões Server-Side `HttpOnly` + Defesa CSRF**:
   - Senhas com hash **Argon2id** (`pwdlib`);
   - Tokens opacos de alta entropia cujo hash **SHA-256** é persistido no Redis (`session:{token_hash}`) com TTL e revogação imediata (`DEL`);
   - Cookie `HttpOnly; SameSite=Lax` aliado ao `CSRFOriginMiddleware` para mutações autenticadas.
3. **Fila Assíncrona (`ARQ`) + Locks Distribuídos Atômicos**:
   - Operações de geração de proposta, revisão por feedback (`LOCAL`, `TARGETED`, `DEEP_RESEARCH`) e síntese retornam `202 Accepted` com um `JobRun` auditável no PostgreSQL;
   - Concorrência por `briefing_id` protegida no Redis com `SET NX EX` e liberação segura comparando proprietário via script Lua em bloco `finally`.
4. **Fronteira de Imutabilidade (*Contextual Bridge*)**:
   - Enquanto em `PLANNING`, briefings geram versões auditáveis `ProposalVersion` (`v1..vN`, no máximo 1 `DRAFT` ou 1 `APPROVED` por briefing via índices únicos parciais no PostgreSQL);
   - Após aprovação e síntese, a estrutura da trilha (`learning_paths`, `path_sections`, `section_items`, `item_resources`) torna-se congelada; apenas `item_progress` é mutável, com bloqueio sequencial server-side (`UNLOCKED` vs. `LOCKED`) derivado em tempo de leitura e escrita.

---

## 2. Pré-requisitos

- **Python 3.12+**
- **[`uv`](https://docs.astral.sh/uv/)** instalado no `PATH`
- **Docker Desktop** (ou Docker Engine + Compose v2) ativo

---

## 3. Variáveis de Ambiente

Copie `backend/.env.example` para `backend/.env` caso queira sobrescrever os defaults locais:

```powershell
Copy-Item backend/.env.example backend/.env
```

| Variável | Default | Descrição |
| --- | --- | --- |
| `APP_ENV` | `development` | Ambiente de execução (`development`, `test`, `production`). Controla flag `Secure` do cookie. |
| `APP_DEBUG` | `false` | Ativa modo debug do FastAPI e `echo` de queries SQL no SQLAlchemy. |
| `DATABASE_URL` | `postgresql+asyncpg://syllabum:syllabum_dev@localhost:5433/syllabum` | DSN assíncrona do PostgreSQL (`5433` no host para não colidir com instalações locais na `5432`). |
| `REDIS_URL` | `redis://localhost:6379/0` | URL do Redis usada para sessões, rate limiting, locks distribuídos e fila ARQ. |
| `CORS_ORIGINS` | `http://localhost:5173` | Lista de origens confiáveis separadas por vírgula (CORS com credenciais + validação `Origin` CSRF). |
| `SESSION_COOKIE_NAME` | `syllabum_session` | Nome do cookie `HttpOnly` de sessão. |
| `SESSION_TTL_SECONDS` | `604800` | Tempo de vida da sessão no Redis e no cookie (padrão: 7 dias). |
| `AUTH_RATE_LIMIT_MAX_ATTEMPTS` | `5` | Máximo de falhas de login por janela (`ip + email`) antes de responder `429`. |
| `AUTH_RATE_LIMIT_WINDOW_SECONDS` | `60` | Janela em segundos do contador de rate limit no Redis. |
| `JOB_LOCK_TTL_SECONDS` | `600` | TTL de segurança do lock distribuído de jobs no Redis. |
| `ARQ_JOB_TIMEOUT_SECONDS` | `300` | Timeout máximo de execução de um job no worker ARQ. |
| `AI_ENGINE_STEP_DELAY_SECONDS` | `0.0` | Latência simulada por etapa no `FakeLearningEngineAdapter` (útil usar `0.4`–`1.0` ao testar polling visual no Frontend). |

---

## 4. Como Executar Localmente (a partir da raiz do repositório)

### 4.1. Subir PostgreSQL e Redis via Docker Compose

```powershell
docker compose up -d
docker compose ps
```

Ambos os containers (`syllabum-postgres` na porta `5433` e `syllabum-redis` na porta `6379`) devem aparecer como `healthy`.

### 4.2. Sincronizar o ambiente virtual Python com `uv`

```powershell
uv sync --directory backend
```

### 4.3. Aplicar e verificar migrações Alembic

```powershell
uv run --directory backend alembic upgrade head
uv run --directory backend alembic current
uv run --directory backend alembic check
```

### 4.4. Iniciar a API HTTP FastAPI (Terminal 1)

```powershell
uv run --directory backend uvicorn product.main:app --reload --host 0.0.0.0 --port 8000
```

- Healthcheck: `http://localhost:8000/health`
- OpenAPI / Swagger UI: `http://localhost:8000/docs`

### 4.5. Iniciar o Worker ARQ em Background (Terminal 2)

```powershell
uv run --directory backend arq product.infrastructure.worker.settings.WorkerSettings
```

Para verificar se o worker está saudável e registrado no Redis:

```powershell
uv run --directory backend arq product.infrastructure.worker.settings.WorkerSettings --check
```

### 4.6. Executar a Suíte de Testes Automatizados

Com os containers `syllabum-postgres` e `syllabum-redis` saudáveis:

```powershell
uv run --directory backend pytest -v
```

> Os testes de banco rodam contra o PostgreSQL real isolados por transação/savepoint com `ROLLBACK` automático ao final de cada teste.

---

## 5. Resumo de Endpoints REST

| Grupo | Método e Rota | Descrição |
| --- | --- | --- |
| **Health** | `GET /health` | Verifica disponibilidade da API. |
| **Auth** | `POST /api/v1/auth/register` | Cadastra usuário (Argon2id) e inicia sessão `HttpOnly`. |
| **Auth** | `POST /api/v1/auth/login` | Autentica com rate limiting e emite cookie de sessão. |
| **Auth** | `POST /api/v1/auth/logout` | Revoga sessão no Redis imediatamente e limpa cookie. |
| **Auth** | `GET /api/v1/auth/me` | Retorna perfil do usuário autenticado. |
| **Briefings** | `POST /api/v1/briefings` | Cria briefing (`PLANNING`) e enfileira proposta `v1` (`202`). |
| **Briefings** | `GET /api/v1/briefings` | Lista briefings do usuário autenticado. |
| **Briefings** | `GET /api/v1/briefings/{briefing_id}` | Detalha um briefing do usuário. |
| **Briefings** | `POST /api/v1/briefings/{briefing_id}/fork` | Deriva novo briefing independente em `PLANNING` (`202`). |
| **Proposals** | `GET /api/v1/briefings/{briefing_id}/proposals` | Lista histórico completo de versões (`v1..vN`). |
| **Proposals** | `POST /api/v1/briefings/{briefing_id}/proposals/{version_number}/feedback` | Submete feedback sobre `DRAFT` atual e enfileira `vN+1` (`202`). |
| **Proposals** | `POST /api/v1/briefings/{briefing_id}/proposals/{version_number}/approve` | Congela proposta/briefing (`APPROVED`) e enfileira síntese (`202`). |
| **Jobs** | `GET /api/v1/jobs/{job_id}` | Consulta `status`, `current_step`, `result_id` ou erro para polling. |
| **Learning Paths** | `GET /api/v1/learning-paths` | Lista trilhas sintetizadas do usuário (aceita `?briefing_id=`). |
| **Learning Paths** | `GET /api/v1/learning-paths/{learning_path_id}` | Retorna trilha aplicando gating sequencial (`LOCKED` omite `items`). |
| **Learning Paths** | `PATCH /api/v1/learning-paths/{learning_path_id}/items/{item_id}/progress` | Atualiza `status`, `notes` e `deliverable_url` em seção `UNLOCKED`. |
| **Learning Paths** | `POST /api/v1/learning-paths/{learning_path_id}/archive` | Arquiva trilha `ACTIVE` preservando leitura histórica. |
