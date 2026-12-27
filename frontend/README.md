# Syllabum — Frontend Web (`frontend/`)

Aplicação SPA (Single-Page Application) da Fase 1 do **Syllabum**: autenticação baseada em sessão `HttpOnly`, criação de briefings estruturados, revisão de propostas versionadas com polling assíncrono (`ARQ`) e execução sequencial de trilhas congeladas no modelo **Contextual Bridge**.

## Stack

- **React 19** + **TypeScript 6** + **Vite 8**
- **TailwindCSS v4** (`@tailwindcss/vite`) + componentes acessíveis estilo **shadcn/ui** (`@radix-ui/*`)
- **React Router v7** para rotas públicas/privadas e workspace dedicado
- **TanStack Query v5** para cache de servidor, invalidação dirigida e polling de jobs
- **React Hook Form** + **Zod v4** para validação de formulários
- **Vitest 5** + **Testing Library** para testes automatizados de UI e hooks

## Pré-requisitos

- **Node.js 22+** (testado com Node 24) e **npm**
- Backend do Syllabum ativo (FastAPI + PostgreSQL + Redis + Worker ARQ — ver `../backend/README.md`) rodando por padrão em `http://localhost:8000`

## Configuração de Ambiente

Crie `frontend/.env` a partir de `frontend/.env.example`:

```bash
cp .env.example .env
```

Variáveis suportadas:

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | URL base da API FastAPI consumida com `credentials: "include"` |

> **Importante (CORS e Cookies `HttpOnly`):** o cliente HTTP (`src/lib/api-client.ts`) realiza chamadas cross-origin com `credentials: "include"`. Certifique-se de que `CORS_ALLOWED_ORIGINS` no `backend/.env` inclua `http://localhost:5173` (origem do Vite dev server).

## Comandos Principais

Execute a partir da pasta `frontend/`:

```bash
# Instalar dependências
npm install

# Subir servidor de desenvolvimento (http://localhost:5173)
npm run dev

# Verificação estrita de tipos TypeScript
npm run typecheck

# Lint (ESLint)
npm run lint

# Suíte automatizada de testes (Vitest + Testing Library)
npm run test

# Build otimizado de produção (saída em dist/)
npm run build

# Pré-visualizar o build de produção localmente
npm run preview
```

## Arquitetura de Pastas

```text
frontend/
├── public/
│   └── logo-mark.png                  # Marca otimizada do Syllabum
└── src/
    ├── app/                           # Providers, QueryClient e Router
    ├── components/
    │   ├── brand/                     # SyllabumLogo
    │   ├── layout/                    # AppShell (sidebar colapsável + atalho `C`)
    │   └── ui/                        # Primitivos shadcn/ui (Radix + Tailwind)
    ├── features/
    │   ├── auth/                      # Login, Register, LivingAuthBackground, RouteGuards
    │   ├── briefings/                 # Criação de briefing, histórico v1..vN, feedback e fork
    │   ├── dashboard/                 # Início (`/`) e Meu Desempenho (`/performance`)
    │   ├── jobs/                      # Polling `useJobPolling`, rastreamento local e JobProgressPage
    │   └── learning-paths/            # Catálogo (`/paths`), Hub (`/paths/:pathId`) e Workspace (`/paths/:pathId/items/:itemId`)
    ├── lib/
    │   ├── api-client.ts              # Wrapper `fetch` com `credentials: "include"` e `ApiError`
    │   ├── types.ts                   # Contratos TypeScript alinhados aos schemas Pydantic do backend
    │   └── utils.ts                   # Utilitário `cn`
    ├── styles/
    │   └── globals.css                # Tokens visuais do Syllabum (Gloock, Geist, Montserrat)
    └── test/
        └── setup.ts                   # Setup JSDOM/Vitest
```

## Principais Rotas

- `/login` e `/register` — Autenticação com cookie `HttpOnly` e redirecionamento automático se autenticado (`GuestOnly`).
- `/` — Início com últimas atividades, tabela de trilhas e projetos ativos.
- `/planning` — Briefings em planejamento com histórico de versões e jobs ativos.
- `/briefings/new` — Criação estruturada de briefing (atalho de teclado `C` fora de campos de texto).
- `/briefings/:briefingId/proposals` — Revisão de ementa `ProposalVersion` (`v1..vN`), exclusões explícitas, modal de feedback (`LOCAL | TARGETED | DEEP_RESEARCH`), aprovação e fork.
- `/jobs/:jobId` — Acompanhamento em tempo real via polling (`useJobPolling`) com parada automática em `SUCCEEDED | FAILED`.
- `/paths` — Catálogo de trilhas com filtros por status (`ACTIVE`, `PLANNING`, `COMPLETED`, `ARCHIVED`).
- `/paths/:pathId` — Hub da Trilha Congelada (projeto fio-condutor, roadmap sequencial `UNLOCKED`/`LOCKED`, arquivamento e fork).
- `/paths/:pathId/items/:itemId` — Workspace de Estudo no modelo **Contextual Bridge**:
  - `STUDY`: ponte conceitual + distinção explícita entre `INGESTED_SOURCE` (fontes abertas) e `CURATED_REFERENCE` (cursos/livros pagos curados com provedor e escopo recomendado), sem campo de entrega.
  - `ACTIVITY` e `MILESTONE`: instruções/entregável, critérios práticos, anotações pessoais e link de entrega (`deliverable_url`).
- `/performance` — Indicadores reais derivados das trilhas e briefings (métricas de tempo/streak e Árvore de Habilidades sinalizadas como `Em breve · v2`).
