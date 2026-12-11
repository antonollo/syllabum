# Proposal

## Why

Programadores que tentam montar planos de estudo com chats genéricos de LLM sofrem com fontes desatualizadas ou alucinadas, currículos que ignoram seu nível prévio e objetivo real, desconexão entre teoria e projeto prático, e perda de estado ao longo das semanas. Esta change estabelece toda a fundação de **Product Engineering (Fase 1)** do MVP do **Syllabum** — modelando o ciclo completo de criação, revisão humana, aprovação imutável e execução de trilhas orientadas a projetos, isolado por contratos formais para receber o motor real de **AI Engineering (Fase 2)** sem retrabalho estrutural.

## What Changes

- **Autenticação completa por sessão (`user-auth`)**: cadastro, login, logout e proteção de rotas usando sessões server-side em cookies `HttpOnly` armazenadas no **Redis**, senhas com hash **Argon2id** no **PostgreSQL** e rate limiting de autenticação no Redis.
- **Ciclo de Briefing e Propostas Versionadas (`briefing-and-proposals`)**: submissão de briefings estruturados (tema, objetivo específico, conhecimento prévio, stack/ambiente e escala de projeto), geração de versões auditáveis de propostas de escopo (`ProposalVersion v1..vN`) estruturadas como ementa de curso (seções ordenadas contendo a sequência planejada de itens `STUDY | ACTIVITY | MILESTONE`, resumo do projeto prático, fontes mapeadas e exclusões explícitas), envio de feedback com roteamento explícito (`LOCAL`, `TARGETED`, `DEEP_RESEARCH`) e aprovação humana como fronteira de imutabilidade — além de *fork* de briefing para derivar novas trilhas.
- **Trilhas Sintetizadas *Contextual Bridge* e Execução Sequencial (`learning-paths`)**: síntese de trilhas congeladas organizadas em seções ordenadas (`Section`) com itens intercalados tipados (`SectionItem`: `STUDY`, `ACTIVITY`, `MILESTONE`), especificação do projeto prático, pontes conceituais curtas e recursos vinculados ao item com distinção explícita entre fontes abertas ingeríveis (`INGESTED_SOURCE`) e referências externas curadas como cursos pagos/livros (`CURATED_REFERENCE`) — acompanhadas de **bloqueio sequencial de seções** (cada seção só desbloqueia após 100% dos itens da seção anterior estarem `DONE`), camada mutável separada de progresso por item (`item_progress`) e conclusão da trilha quando todos os itens estiverem `DONE`.
- **Infraestrutura de Jobs Assíncronos e Fronteira com IA (`async-jobs`)**: execução assíncrona via **ARQ + Redis** em processo worker dedicado, rastreamento persistente em `JobRun` no PostgreSQL, locks de concorrência/idempotência no Redis, acompanhamento por **Polling** (`GET /jobs/{id}`) no Frontend, e isolamento por **Ports & Adapters** (`contracts/`, `product/`, `ai_engine/`) operando na Fase 1 com um `FakeLearningEngineAdapter` determinístico.
- **Fora de escopo neste MVP**: Modo Tutor, Modo Debugger, streaming via SSE e implementação real de LLMs/RAG/MCP/Deep Research (reservados para a Fase 2 — AI Engineering — e versões pós-MVP).
- **Diretriz Pedagógica de Execução (Co-implementação e Checkpoints)**: durante a aplicação desta change (`apply`), o agente **não deve implementar todo o código sozinho**. O desenvolvimento será conduzido em co-implementação guiada — o agente estrutura boilerplate/contratos e deixa intencionalmente lacunas bem delimitadas (funções de negócio, interações com Redis/ARQ, validações de invariantes, hooks de polling) para o desenvolvedor implementar e revisar, encerrando cada fase de `tasks.md` com uma bateria de perguntas conceituais e arquiteturais sobre o que foi construído.

## Capabilities

### New Capabilities
- `user-auth`: Autenticação completa de usuários com cadastro, login, logout, hash Argon2id, sessões server-side em cookies `HttpOnly` no Redis, rate limiting e isolamento de recursos por usuário.
- `briefing-and-proposals`: Gestão de briefings estruturados de estudo, ementas versionadas e auditáveis de escopo (`DRAFT`, `REJECTED`, `APPROVED`) com seções e itens planejados, roteamento de feedback de revisão, aprovação humana e *fork* de briefing.
- `learning-paths`: Síntese e consulta de trilhas de aprendizado no modelo *Contextual Bridge* (`Section -> SectionItem[STUDY | ACTIVITY | MILESTONE]`), garantia de imutabilidade estrutural pós-aprovação, bloqueio sequencial de seções no backend e registro mutável de progresso (`item_progress`) até a conclusão integral de todos os itens.
- `async-jobs`: Enfileiramento e processamento assíncrono de operações longas com ARQ + Redis, locks de idempotência/concorrência, persistência de estado em `JobRun`, contrato `LearningEnginePort` com `FakeLearningEngineAdapter` e consulta de progresso via polling HTTP.

### Modified Capabilities
<!-- Nenhuma capability existente está sendo modificada (repositório inicial). -->

## Impact

- **Backend (`backend/`)**: Criação da arquitetura de Monólito Modular em Python (`uv`, FastAPI, SQLAlchemy Async + Alembic, Pydantic v2, `arq`, `redis`, `pwdlib`/`argon2-cffi`, `pytest`) organizada em `src/contracts/`, `src/product/` e `src/ai_engine/`.
- **Frontend (`frontend/`)**: Estruturação da SPA em React + Vite + TypeScript + TailwindCSS + shadcn/ui (guiada pelos protótipos no Figma / `docs/prototypes/` como fonte da verdade visual e pelas specs OpenSpec como fonte da verdade de domínio) cobrindo fluxos de autenticação, formulário de briefing, acompanhamento de jobs via polling, tela de revisão/aprovação de ementa e workspace de execução sequencial por seções e itens.
- **Infraestrutura Local**: Adição de configuração de ambiente de desenvolvimento (Docker Compose para **PostgreSQL** e **Redis**, variáveis de ambiente e processos `api` + `worker`).
- **Fluxo de Trabalho / Aprendizado**: Aplicação guiada com lacunas intencionais de código para co-autoria humana e checkpoints obrigatórios de revisão arquitetural ao fim de cada fase de tarefas.
