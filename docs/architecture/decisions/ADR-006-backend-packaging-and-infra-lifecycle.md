# ADR-006: Empacotamento `src/` com Hatchling e Ciclo de Vida Explícito de Infraestrutura (`lifespan` + Factories)

- **Status:** Accepted
- **Data:** 2026-12-11
- **Decisores:** antonollo (Autor / Desenvolvedor Principal)
- **Relacionados:** [ADR-001](./ADR-001-modular-monolith-ports-and-adapters.md), [ADR-004](./ADR-004-async-jobs-arq-redis-and-polling.md), [design.md](../../../openspec/changes/syllabum-mvp-foundation/design.md)

---

## 1. Contexto e Problema

Ao iniciar a implementação do backend Python (`backend/`) na Fase 1 do MVP do Syllabum — organizado como Monólito Modular em três pacotes irmãos (`contracts`, `product`, `ai_engine`, conforme [ADR-001](./ADR-001-modular-monolith-ports-and-adapters.md)) com stack 100% assíncrona (`FastAPI`, `SQLAlchemy 2.0 Async + asyncpg`, `Alembic`, `redis.asyncio`, `ARQ` e `pytest-asyncio`) — surgiram dois problemas fundacionais interligados:

1. **Eixo 1 — Ciclo de vida de pools assíncronos (PostgreSQL e Redis):** o backend precisa gerenciar um `AsyncEngine` (pool de conexões PostgreSQL), uma fábrica `async_sessionmaker` e um cliente `redis.asyncio` compartilhados pelas rotas HTTP. Se esses objetos forem criados como singletons globais no momento do `import`, surgem vazamentos de conexões no encerramento da API e falhas recorrentes no `pytest-asyncio` (pools presos a um *event loop* já encerrado entre testes).
2. **Eixo 2 — Resolução uniforme de pacotes no `src/` layout:** com três pacotes de primeiro nível dentro de `backend/src/` (`contracts`, `product`, `ai_engine`), comandos diferentes (`uvicorn`, `alembic`, `arq`, `pytest`) precisam resolver `from contracts...` e `from product...` da mesma forma, sem exigir ajustes manuais de `PYTHONPATH` por terminal ou por ferramenta.

## 2. Alternativas Consideradas

### Eixo 1 — Ciclo de Vida de Infraestrutura (DB + Redis)

#### Alternativa 1A — Factories explícitas + `lifespan` do FastAPI (`app.state`) + `Depends`
- **Descrição:** Expor funções construtoras puras (`create_db_engine`, `create_session_factory`, `create_redis_client`), inicializá-las no gerenciador de contexto `lifespan` da fábrica `create_app()`, guardá-las em `app.state` e fechá-las em bloco `finally` (`await close_redis_client(...)` e `await engine.dispose()`). As rotas consomem recursos via dependências FastAPI (`get_db_session`, `get_redis`).
- **Prós:**
  - Ciclo de vida explícito de abertura e fechamento de conexões TCP no startup/shutdown.
  - Cada instância de `create_app()` nos testes nasce e morre no mesmo *event loop* do teste, eliminando erros de *event loop* fechado com `asyncpg` e `redis.asyncio`.
  - Facilita substituir configurações (`Settings`) por instância em testes de integração.
- **Contras / Trade-offs:**
  - Exige ~15–20 linhas extras de wiring no `lifespan` e acesso via `request.app.state` nas dependências.
  - Testes que usam `httpx.ASGITransport` sem entrar no contexto `lifespan` não disparam startup/shutdown automaticamente (exigindo uso explícito de `lifespan_context` quando precisam de DB/Redis).

#### Alternativa 1B — Singletons globais em nível de módulo
- **Descrição:** Instanciar `engine = create_async_engine(...)` e `redis_client = Redis.from_url(...)` diretamente no topo dos módulos `session.py` e `redis.py`.
- **Prós:**
  - Menor quantidade inicial de código e imports diretos sem depender de `request.app.state`.
- **Contras / Trade-offs:**
  - Efeitos colaterais no `import` (leitura de ambiente e criação de pools acontecem antes mesmo da aplicação subir).
  - Alto atrito com `pytest-asyncio` no modo de *event loop* por função (`function` scope), gerando erros difíceis de diagnosticar em `asyncpg`.
  - Encerramento limpo de pools depende de ganchos separados fáceis de esquecer.

---

### Eixo 2 — Empacotamento do `src/` Layout

#### Alternativa 2A — Build backend `hatchling` com pacotes explícitos no `pyproject.toml`
- **Descrição:** Declarar `[build-system]` usando `hatchling` e listar `packages = ["src/contracts", "src/product", "src/ai_engine"]` em `[tool.hatch.build.targets.wheel]`, fazendo `uv sync` instalar os três pacotes em modo editável dentro do `.venv`.
- **Prós:**
  - Resolução de imports idêntica para `uv run pytest`, `uv run alembic`, `uv run uvicorn` e `uv run arq`, sem `PYTHONPATH` manual.
  - Reforça a fronteira entre os três pacotes de primeiro nível definidos na [ADR-001](./ADR-001-modular-monolith-ports-and-adapters.md).
- **Contras / Trade-offs:**
  - Adiciona ~6 linhas de configuração de build no `pyproject.toml` e um passo rápido de build editável pelo `uv`.
  - Novos pacotes de topo sob `backend/src/` precisam ser adicionados explicitamente à lista `packages`.

#### Alternativa 2B — Configuração apenas via `pythonpath = ["src"]` no `pytest` + flags manuais nas CLIs
- **Descrição:** Não declarar `[build-system]`, configurando `pythonpath = ["src"]` no `pytest` e passando `--app-dir src` ou `PYTHONPATH=src` ao rodar `uvicorn`, `alembic` e `arq`.
- **Prós:**
  - `pyproject.toml` ligeiramente mais curto, sem etapa de build editável.
- **Contras / Trade-offs:**
  - Comportamento inconsistente entre ferramentas: testes passam, mas `alembic` ou o worker `arq` falham com `ModuleNotFoundError` se a variável `PYTHONPATH` for esquecida.
  - Aumenta atrito operacional no Windows/PowerShell onde a sintaxe de variáveis de ambiente por comando difere de shells POSIX.

## 3. Decisão e Justificativa

**Decisão:** Adotar conjuntamente a **Alternativa 1A (`lifespan` + Factories em `app.state`)** e a **Alternativa 2A (`src/` layout empacotado com `hatchling`)**.

- No **Eixo 1**, o pequeno custo extra de wiring no `lifespan` se paga imediatamente ao evitar vazamento de conexões e conflitos de *event loop* em testes assíncronos com `asyncpg` e `redis.asyncio`, mantendo o controle sobre abertura e fechamento de recursos explícito e didático.
- No **Eixo 2**, empacotar `contracts`, `product` e `ai_engine` via `hatchling` garante que todas as ferramentas do ecossistema (`pytest`, `alembic`, `uvicorn`, `arq`) compartilhem exatamente o mesmo grafo de imports sem depender de variáveis de ambiente manuais.

*(Nota operacional: a fixação da versão local do interpretador Python `3.12` em `backend/.python-version` para garantir disponibilidade de wheels pré-compilados no Windows é tratada como convenção de ambiente local e documentada no `backend/README.md`, fora do escopo desta ADR.)*

## 4. Consequências

### Positivas
- Startup e shutdown de PostgreSQL (`AsyncEngine`) e Redis (`redis.asyncio`) ficam concentrados em um único ponto auditável (`create_app` em `product/main.py`).
- O worker `ARQ` (Fase 3) poderá reutilizar exatamente as mesmas factories (`create_db_engine`, `create_session_factory`, `create_redis_client`) em seus próprios hooks `on_startup`/`on_shutdown`, sem herdar estado global da API HTTP.
- Todos os comandos `uv run ...` funcionam de maneira previsível tanto no Windows quanto em Linux/CI.

### Negativas e Riscos Aceitos
- Código de rotas depende de `request.app.state` (encapsulado em `product/api/dependencies.py`), o que requer atenção ao escrever testes de integração para entrar no contexto `lifespan` quando a rota precisar de banco ou Redis.
- Caso um quarto pacote de topo seja adicionado em `backend/src/`, será necessário incluí-lo em `[tool.hatch.build.targets.wheel].packages`.

### Condições de Revisão
- Extração futura de `ai_engine/` para um pacote ou repositório separado (revisando a lista `packages` em `pyproject.toml`).
- Adoção de um contêiner formal de Injeção de Dependência caso o grafo de dependências em `app.state` cresça além do que o `lifespan` + `Depends` do FastAPI conseguem manter legível.

## 5. Referências

- [ADR-001: Topologia em Monólito Modular com Ports & Adapters](./ADR-001-modular-monolith-ports-and-adapters.md)
- [FastAPI — Lifespan Events](https://fastapi.tiangolo.com/advanced/events/)
- [SQLAlchemy 2.0 — AsyncIO Extension (`expire_on_commit` e `AsyncEngine`)](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html)
- [backend/pyproject.toml](../../../backend/pyproject.toml)
