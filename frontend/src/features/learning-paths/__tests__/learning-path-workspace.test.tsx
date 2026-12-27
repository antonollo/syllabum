import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { createAppQueryClient } from "@/app/query-client";
import { AppRoutes } from "@/app/router";
import { TooltipProvider } from "@/components/ui/tooltip";
import type { Briefing, LearningPathDetail, UserPublic } from "@/lib/types";

const MOCK_USER: UserPublic = {
  id: "user-1",
  name: "Antônio Silva",
  email: "antonio@syllabum.dev",
  created_at: "2026-01-10T10:00:00Z",
};

const MOCK_BRIEFING: Briefing = {
  id: "brief-1",
  parent_briefing_id: null,
  topic: "FastAPI + SQLAlchemy Async",
  practical_goal: "Construir uma API modular com workers ARQ",
  prior_knowledge: "Python intermediário",
  stack_context: "Python 3.12, FastAPI, PostgreSQL",
  project_scale: "MEDIUM",
  additional_notes: null,
  status: "APPROVED",
  approved_at: "2026-01-11T10:00:00Z",
  created_at: "2026-01-10T10:00:00Z",
  updated_at: "2026-01-11T10:00:00Z",
};

function makeInitialPath(
  overrides: Partial<LearningPathDetail> = {},
): LearningPathDetail {
  return {
    id: "path-1",
    briefing_id: "brief-1",
    proposal_version_id: "prop-1",
    title: "API Assíncrona com FastAPI e ARQ",
    project_specification:
      "Serviço completo de filas assíncronas com PostgreSQL e Redis.",
    status: "ACTIVE",
    total_items: 3,
    completed_items: 1,
    completed_at: null,
    archived_at: null,
    created_at: "2026-01-11T11:00:00Z",
    updated_at: "2026-01-11T12:00:00Z",
    sections: [
      {
        id: "sec-1",
        order_index: 1,
        title: "Fundamentos Assíncronos",
        summary: "Event loop, SQLAlchemy 2.0 Async e sessões seguras.",
        lock_status: "UNLOCKED",
        total_items: 2,
        completed_items: 1,
        items: [
          {
            id: "item-study-1",
            order_index: 1,
            item_type: "STUDY",
            title: "Sessões Async no SQLAlchemy 2.0",
            conceptual_bridge:
              "Entenda como o pool de conexões evita bloqueios no event loop antes de abrir transações no seu serviço.",
            instructions: null,
            deliverable_description: null,
            criteria: null,
            resources: [
              {
                id: "res-open-1",
                order_index: 1,
                source_kind: "INGESTED_SOURCE",
                title: "SQLAlchemy 2.0 AsyncIO Docs",
                url: "https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html",
                provider: null,
                recommended_scope: null,
                relevance_note:
                  "Referência oficial sobre AsyncSession e expire_on_commit=False.",
              },
              {
                id: "res-curated-1",
                order_index: 2,
                source_kind: "CURATED_REFERENCE",
                title: "Architecture Patterns with Python",
                url: "https://www.cosmicpython.com/",
                provider: "O'Reilly Media",
                recommended_scope: "Capítulos 2 e 6 (Repository e Unit of Work)",
                relevance_note:
                  "Aprofunda o isolamento entre domínio e persistência.",
              },
            ],
            progress: {
              status: "DONE",
              notes: "Revisar expire_on_commit",
              deliverable_url: null,
              completed_at: "2026-01-11T12:00:00Z",
              updated_at: "2026-01-11T12:00:00Z",
            },
          },
          {
            id: "item-milestone-1",
            order_index: 2,
            item_type: "MILESTONE",
            title: "Marco 1: Repositório Async com Testes",
            conceptual_bridge: null,
            instructions: null,
            deliverable_description:
              "Implemente o repositório de jobs com testes integrados em PostgreSQL.",
            criteria: [
              "Pool configurado via AsyncEngine",
              "Testes de integração passando com rollback isolado",
            ],
            resources: [],
            progress: {
              status: "IN_PROGRESS",
              notes: null,
              deliverable_url: null,
              completed_at: null,
              updated_at: "2026-01-11T12:00:00Z",
            },
          },
        ],
      },
      {
        id: "sec-2",
        order_index: 2,
        title: "Workers Distribuídos com ARQ",
        summary: "Filas no Redis, retries e locks atômicos.",
        lock_status: "LOCKED",
        total_items: 1,
        completed_items: 0,
        items: [],
      },
    ],
    ...overrides,
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function renderAt(initialEntry: string) {
  const queryClient = createAppQueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <TooltipProvider delayDuration={0}>
        <MemoryRouter initialEntries={[initialEntry]}>
          <AppRoutes />
        </MemoryRouter>
      </TooltipProvider>
    </QueryClientProvider>,
  );
}

describe("Workspace da Trilha Congelada e Execução Sequencial (Task 6.3)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("exibe seções UNLOCKED e LOCKED no Hub da Trilha e permite arquivar mudando para somente leitura", async () => {
    const user = userEvent.setup();
    let currentPath = makeInitialPath();
    let archiveCalled = false;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.endsWith("/api/v1/auth/me")) return jsonResponse(MOCK_USER);
      if (url.endsWith("/api/v1/briefings")) return jsonResponse([MOCK_BRIEFING]);
      if (url.endsWith("/api/v1/briefings/brief-1"))
        return jsonResponse(MOCK_BRIEFING);
      if (url.endsWith("/api/v1/learning-paths")) return jsonResponse([]);
      if (url.endsWith("/api/v1/learning-paths/path-1") && method === "GET") {
        return jsonResponse(currentPath);
      }
      if (
        url.endsWith("/api/v1/learning-paths/path-1/archive") &&
        method === "POST"
      ) {
        archiveCalled = true;
        currentPath = {
          ...currentPath,
          status: "ARCHIVED",
          archived_at: "2026-01-12T10:00:00Z",
        };
        return jsonResponse(currentPath);
      }
      return jsonResponse({ detail: `Unexpected ${method} ${url}` }, 404);
    });

    renderAt("/paths/path-1");

    expect(
      await screen.findByRole("heading", {
        name: /API Assíncrona com FastAPI e ARQ/i,
      }),
    ).toBeInTheDocument();

    // Seção 1 desbloqueada com itens visíveis
    expect(screen.getByTestId("unlocked-section-1")).toBeInTheDocument();
    expect(
      screen.getByText(/Sessões Async no SQLAlchemy 2\.0/i),
    ).toBeInTheDocument();

    // Seção 2 bloqueada com indicação de regra sequencial
    const lockedSection = screen.getByTestId("locked-section-2");
    expect(lockedSection).toHaveTextContent(/Bloqueada/i);
    expect(lockedSection).toHaveTextContent(
      /Conclua 100% da seção anterior para desbloquear/i,
    );

    // Arquivar trilha via modal de confirmação
    await user.click(screen.getByRole("button", { name: /Arquivar Trilha/i }));
    await user.click(
      await screen.findByRole("button", { name: /Confirmar Arquivamento/i }),
    );

    await waitFor(() => {
      expect(archiveCalled).toBe(true);
    });

    expect(
      await screen.findByText(/Trilha Arquivada — Modo Somente Leitura/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Arquivar Trilha/i }),
    ).not.toBeInTheDocument();
  });

  it("renderiza STUDY com Ponte Conceitual, distingue fontes abertas de cursos pagos e omite deliverable_url", async () => {
    const user = userEvent.setup();
    const initialPath = makeInitialPath();
    let capturedPatchBody: Record<string, unknown> | null = null;

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.endsWith("/api/v1/auth/me")) return jsonResponse(MOCK_USER);
      if (url.endsWith("/api/v1/briefings")) return jsonResponse([MOCK_BRIEFING]);
      if (url.endsWith("/api/v1/learning-paths/path-1") && method === "GET") {
        return jsonResponse(initialPath);
      }
      if (
        url.endsWith(
          "/api/v1/learning-paths/path-1/items/item-study-1/progress",
        ) &&
        method === "PATCH"
      ) {
        capturedPatchBody = JSON.parse(String(init?.body ?? "{}")) as Record<
          string,
          unknown
        >;
        return jsonResponse(initialPath);
      }
      return jsonResponse({ detail: `Unexpected ${method} ${url}` }, 404);
    });

    renderAt("/paths/path-1/items/item-study-1");

    expect(
      await screen.findByRole("heading", {
        name: /Sessões Async no SQLAlchemy 2\.0/i,
      }),
    ).toBeInTheDocument();

    // Ponte Conceitual
    expect(
      screen.getByText(/pool de conexões evita bloqueios no event loop/i),
    ).toBeInTheDocument();

    // Distinção visual entre INGESTED_SOURCE e CURATED_REFERENCE
    expect(
      screen.getByText(/Fontes Abertas & Documentação/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/SQLAlchemy 2\.0 AsyncIO Docs/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Referências Curadas & Cursos Pagos/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/O'Reilly Media/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Capítulos 2 e 6 \(Repository e Unit of Work\)/i),
    ).toBeInTheDocument();

    // STUDY não deve renderizar input de deliverable_url
    expect(
      screen.queryByLabelText(/Link da entrega/i),
    ).not.toBeInTheDocument();

    // Salva apenas anotações pessoais (sem enviar deliverable_url)
    const notesBox = screen.getByLabelText(/Anotações pessoais/i);
    await user.clear(notesBox);
    await user.type(notesBox, "Usar async_sessionmaker com expire_on_commit=False");
    await user.click(
      screen.getByRole("button", { name: /Salvar Anotações/i }),
    );

    await waitFor(() => {
      expect(capturedPatchBody).toEqual({
        notes: "Usar async_sessionmaker com expire_on_commit=False",
      });
    });
  });

  it("salva entrega em MILESTONE e desbloqueia a próxima seção ao concluir 100% da seção atual", async () => {
    const user = userEvent.setup();
    let currentPath = makeInitialPath();
    const patchPayloads: Array<Record<string, unknown>> = [];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = (init?.method ?? "GET").toUpperCase();

      if (url.endsWith("/api/v1/auth/me")) return jsonResponse(MOCK_USER);
      if (url.endsWith("/api/v1/briefings")) return jsonResponse([MOCK_BRIEFING]);
      if (url.endsWith("/api/v1/learning-paths")) return jsonResponse([]);
      if (url.endsWith("/api/v1/learning-paths/path-1") && method === "GET") {
        return jsonResponse(currentPath);
      }
      if (
        url.endsWith(
          "/api/v1/learning-paths/path-1/items/item-milestone-1/progress",
        ) &&
        method === "PATCH"
      ) {
        const body = JSON.parse(String(init?.body ?? "{}")) as Record<
          string,
          unknown
        >;
        patchPayloads.push(body);

        if (body.status === "DONE") {
          currentPath = {
            ...currentPath,
            completed_items: 2,
            sections: [
              {
                ...currentPath.sections[0],
                completed_items: 2,
                items: currentPath.sections[0].items.map((item) =>
                  item.id === "item-milestone-1"
                    ? {
                        ...item,
                        progress: {
                          ...item.progress,
                          status: "DONE",
                          completed_at: "2026-01-12T10:00:00Z",
                        },
                      }
                    : item,
                ),
              },
              {
                ...currentPath.sections[1],
                lock_status: "UNLOCKED",
                items: [
                  {
                    id: "item-activity-2",
                    order_index: 1,
                    item_type: "ACTIVITY",
                    title: "Configurar Worker ARQ com Lock no Redis",
                    conceptual_bridge: null,
                    instructions: "Crie a task assíncrona com lock SET NX EX.",
                    deliverable_description: null,
                    criteria: ["Lock liberado em finally"],
                    resources: [],
                    progress: {
                      status: "TODO",
                      notes: null,
                      deliverable_url: null,
                      completed_at: null,
                      updated_at: "2026-01-12T10:00:00Z",
                    },
                  },
                ],
              },
            ],
          };
        } else {
          currentPath = {
            ...currentPath,
            sections: currentPath.sections.map((section, idx) =>
              idx !== 0
                ? section
                : {
                    ...section,
                    items: section.items.map((item) =>
                      item.id === "item-milestone-1"
                        ? {
                            ...item,
                            progress: {
                              ...item.progress,
                              notes: (body.notes as string | null) ?? null,
                              deliverable_url:
                                (body.deliverable_url as string | null) ?? null,
                            },
                          }
                        : item,
                    ),
                  },
            ),
          };
        }

        return jsonResponse(currentPath);
      }
      return jsonResponse({ detail: `Unexpected ${method} ${url}` }, 404);
    });

    renderAt("/paths/path-1/items/item-milestone-1");

    expect(
      await screen.findByRole("heading", {
        name: /Marco 1: Repositório Async com Testes/i,
      }),
    ).toBeInTheDocument();

    // Critérios do marco exibidos
    expect(
      screen.getByText(/Pool configurado via AsyncEngine/i),
    ).toBeInTheDocument();

    // Preenche notas + link de entrega
    await user.type(
      screen.getByLabelText(/Anotações pessoais/i),
      "Todos os testes passando localmente.",
    );
    await user.type(
      screen.getByLabelText(/Link da entrega/i),
      "https://github.com/antonio/syllabum-demo",
    );
    await user.click(
      screen.getByRole("button", { name: /Salvar Notas e Entrega/i }),
    );

    await waitFor(() => {
      expect(patchPayloads[0]).toEqual({
        notes: "Todos os testes passando localmente.",
        deliverable_url: "https://github.com/antonio/syllabum-demo",
      });
    });

    // Marca como DONE e verifica desbloqueio imediato da Seção 2
    await user.click(screen.getByRole("button", { name: /^Concluído$/i }));

    expect(
      await screen.findByText(/Nova seção desbloqueada:/i),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("link", {
        name: /Próximo: Configurar Worker ARQ com Lock no Redis/i,
      }),
    ).toBeInTheDocument();
    const outlineSidebar = screen.getByLabelText(/Conteúdo da trilha/i);
    expect(
      within(outlineSidebar).getByText(
        /Configurar Worker ARQ com Lock no Redis/i,
      ),
    ).toBeInTheDocument();
  });

  it("bloqueia controles de edição no Workspace quando a trilha está ARCHIVED", async () => {
    const archivedPath = makeInitialPath({
      status: "ARCHIVED",
      archived_at: "2026-01-12T10:00:00Z",
    });

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return jsonResponse(MOCK_USER);
      if (url.endsWith("/api/v1/briefings")) return jsonResponse([MOCK_BRIEFING]);
      if (url.endsWith("/api/v1/learning-paths/path-1"))
        return jsonResponse(archivedPath);
      return jsonResponse({ detail: `Unexpected ${url}` }, 404);
    });

    renderAt("/paths/path-1/items/item-milestone-1");

    expect(
      await screen.findByText(/Trilha Arquivada — modo somente leitura/i),
    ).toBeInTheDocument();

    expect(screen.getByLabelText(/Anotações pessoais/i)).toBeDisabled();
    expect(screen.getByLabelText(/Link da entrega/i)).toBeDisabled();
    expect(
      screen.getByRole("button", { name: /Salvar Notas e Entrega/i }),
    ).toBeDisabled();
    expect(screen.getByRole("button", { name: /^Concluído$/i })).toBeDisabled();
  });
});
