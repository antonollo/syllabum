import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AppProviders } from "@/app/providers";
import { createAppQueryClient } from "@/app/query-client";
import { AppRoutes } from "@/app/router";
import { clearAllTrackedJobs } from "@/features/jobs/lib/active-jobs-store";
import type {
  Briefing,
  JobRun,
  ProposalVersion,
  UserPublic,
} from "@/lib/types";

const MOCK_USER: UserPublic = {
  id: "11111111-1111-4111-8111-111111111111",
  name: "Antonio Gabriel",
  email: "antonio@syllabum.dev",
  created_at: "2026-12-20T12:00:00Z",
};

const MOCK_BRIEFING: Briefing = {
  id: "22222222-2222-4222-8222-222222222222",
  parent_briefing_id: null,
  topic: "FastAPI Async com ARQ",
  practical_goal: "Construir API com sessões Redis e fila assíncrona",
  prior_knowledge: "Python intermediário e SQL básico",
  stack_context: "Python 3.12, FastAPI, Redis, PostgreSQL",
  project_scale: "MEDIUM",
  additional_notes: null,
  status: "PLANNING",
  approved_at: null,
  created_at: "2026-12-27T10:00:00Z",
  updated_at: "2026-12-27T10:05:00Z",
};

const MOCK_PROPOSAL_V1: ProposalVersion = {
  id: "33333333-3333-4333-8333-333333333331",
  briefing_id: MOCK_BRIEFING.id,
  version_number: 1,
  status: "REJECTED",
  route_taken: null,
  route_rationale: null,
  rejection_feedback: "Incluir Docker Compose para subir Postgres e Redis",
  project_summary: "API de eventos v1",
  sections: [
    {
      order_index: 1,
      title: "Fundação Async",
      summary: "Setup inicial de FastAPI e SQLAlchemy Async",
      planned_items: [
        {
          order_index: 1,
          item_type: "STUDY",
          title: "Event loop e async/await",
          objective: "Compreender concorrência cooperativa no Python.",
        },
      ],
    },
  ],
  mapped_sources: [
    {
      title: "FastAPI Official Docs",
      source_kind: "INGESTED_SOURCE",
      rationale: "Referência oficial para rotas assíncronas.",
      url: "https://fastapi.tiangolo.com",
    },
  ],
  explicit_exclusions: [
    {
      topic: "Sintaxe básica de Python",
      reason: "Você já domina Python intermediário.",
    },
  ],
  created_at: "2026-12-27T10:01:00Z",
  approved_at: null,
  rejected_at: "2026-12-27T10:03:00Z",
};

const MOCK_PROPOSAL_V2: ProposalVersion = {
  ...MOCK_PROPOSAL_V1,
  id: "33333333-3333-4333-8333-333333333332",
  version_number: 2,
  status: "DRAFT",
  route_taken: "TARGETED",
  route_rationale: "Busca pontual para incluir Docker Compose.",
  rejection_feedback: null,
  project_summary: "API de eventos v2 com Docker Compose",
  sections: [
    {
      order_index: 1,
      title: "Fundação Async & Docker Compose",
      summary: "Subir Postgres e Redis juntos com healthchecks.",
      planned_items: [
        {
          order_index: 1,
          item_type: "STUDY",
          title: "Docker Compose com healthchecks",
          objective: "Garantir ordem de inicialização dos containers.",
        },
        {
          order_index: 2,
          item_type: "ACTIVITY",
          title: "Configurar compose local",
          objective: "Subir banco e cache com um único comando.",
        },
        {
          order_index: 3,
          item_type: "MILESTONE",
          title: "Ambiente local verde",
          objective: "Validar conexão de API e worker aos serviços.",
        },
      ],
    },
  ],
  mapped_sources: [
    ...MOCK_PROPOSAL_V1.mapped_sources,
    {
      title: "Curso Prático de FastAPI (Recorte)",
      source_kind: "CURATED_REFERENCE",
      rationale: "Aulas específicas sobre ARQ sem repetir o básico.",
      url: null,
    },
  ],
  created_at: "2026-12-27T10:04:00Z",
  rejected_at: null,
};

const MOCK_JOB: JobRun = {
  id: "44444444-4444-4444-8444-444444444444",
  job_type: "INITIAL_PROPOSAL",
  target_type: "BRIEFING",
  target_id: MOCK_BRIEFING.id,
  status: "RUNNING",
  current_step: "Mapeando fontes abertas",
  result_id: null,
  error_message: null,
  created_at: "2026-12-27T10:00:00Z",
  started_at: "2026-12-27T10:00:01Z",
  finished_at: null,
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function renderAppAt(initialPath: string) {
  const queryClient = createAppQueryClient();
  return render(
    <AppProviders queryClient={queryClient}>
      <MemoryRouter initialEntries={[initialPath]}>
        <AppRoutes />
      </MemoryRouter>
    </AppProviders>,
  );
}

describe("Fluxo de Briefing, Propostas Versionadas, Feedback, Aprovação e Fork (Task 6.2)", () => {
  it("submete novo briefing estruturado e navega para a tela de acompanhamento de Job", async () => {
    clearAllTrackedJobs();
    const user = userEvent.setup();

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/v1/auth/me")) return jsonResponse(MOCK_USER);
      if (url.endsWith("/api/v1/briefings") && method === "GET") {
        return jsonResponse([]);
      }
      if (url.endsWith("/api/v1/briefings") && method === "POST") {
        return jsonResponse(
          { briefing: MOCK_BRIEFING, job: MOCK_JOB },
          202,
        );
      }
      if (url.endsWith(`/api/v1/briefings/${MOCK_BRIEFING.id}`)) {
        return jsonResponse(MOCK_BRIEFING);
      }
      if (url.endsWith(`/api/v1/jobs/${MOCK_JOB.id}`)) {
        return jsonResponse(MOCK_JOB);
      }
      return jsonResponse({ detail: "Not mocked" }, 404);
    });

    renderAppAt("/briefings/new");

    await screen.findByRole("heading", { name: /novo briefing/i });

    await user.type(
      screen.getByLabelText(/tema de estudo/i),
      "FastAPI Async com ARQ",
    );
    await user.type(
      screen.getByLabelText(/objetivo prático específico/i),
      "Construir API com sessões Redis e fila assíncrona",
    );
    await user.type(
      screen.getByLabelText(/conhecimento prévio/i),
      "Python intermediário e SQL básico",
    );

    await user.click(screen.getByRole("button", { name: /gerar proposta v1/i }));

    expect(
      await screen.findByRole("heading", { name: /gerando proposta v1/i }),
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/mapeando fontes abertas/i),
    ).toBeInTheDocument();
  });

  it("exibe histórico de versões v1..v2, exclusões explícitas, envia feedback no modal Alt10 e permite aprovar", async () => {
    clearAllTrackedJobs();
    const user = userEvent.setup();
    const feedbackCalls: string[] = [];

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/v1/auth/me")) return jsonResponse(MOCK_USER);
      if (url.endsWith("/api/v1/briefings") && method === "GET") {
        return jsonResponse([MOCK_BRIEFING]);
      }
      if (url.endsWith(`/api/v1/briefings/${MOCK_BRIEFING.id}`)) {
        return jsonResponse(MOCK_BRIEFING);
      }
      if (url.endsWith(`/api/v1/briefings/${MOCK_BRIEFING.id}/proposals`)) {
        return jsonResponse([MOCK_PROPOSAL_V1, MOCK_PROPOSAL_V2]);
      }
      if (
        url.endsWith(
          `/api/v1/briefings/${MOCK_BRIEFING.id}/proposals/2/feedback`,
        ) &&
        method === "POST"
      ) {
        feedbackCalls.push(String(init?.body ?? ""));
        return jsonResponse(
          {
            job: {
              ...MOCK_JOB,
              id: "55555555-5555-4555-8555-555555555555",
              job_type: "FEEDBACK_REVISION",
            },
          },
          202,
        );
      }
      if (url.endsWith("/api/v1/jobs/55555555-5555-4555-8555-555555555555")) {
        return jsonResponse({
          ...MOCK_JOB,
          id: "55555555-5555-4555-8555-555555555555",
          job_type: "FEEDBACK_REVISION",
        });
      }
      return jsonResponse({ detail: "Not mocked" }, 404);
    });

    renderAppAt(`/briefings/${MOCK_BRIEFING.id}/proposals`);

    expect(
      await screen.findByRole("heading", {
        name: /análise e validação do escopo/i,
      }),
    ).toBeInTheDocument();

    // Deve exibir a v2 (mais recente) por padrão com rota TARGETED, itens e exclusões
    expect(
      screen.getByText(/API de eventos v2 com Docker Compose/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/Roteamento \(TARGETED\):/i)).toBeInTheDocument();
    expect(screen.getByText(/Sintaxe básica de Python/i)).toBeInTheDocument();
    expect(screen.getByText(/Fonte Aberta/i)).toBeInTheDocument();
    expect(screen.getByText(/Referência Curada/i)).toBeInTheDocument();

    // Alterna para a v1 no histórico e verifica o feedback de rejeição registrado
    await user.click(screen.getByRole("button", { name: /v1/i }));
    expect(
      await screen.findByText(
        /Incluir Docker Compose para subir Postgres e Redis/i,
      ),
    ).toBeInTheDocument();

    // Volta para v2, abre o modal Ajustar Trilha e envia feedback
    await user.click(screen.getByRole("button", { name: /v2/i }));
    await user.click(screen.getByRole("button", { name: /ajustar trilha/i }));

    await user.type(
      await screen.findByLabelText(/o que você deseja ajustar/i),
      "Adicionar testes de concorrência",
    );
    await user.click(
      screen.getByRole("button", { name: /gerar proposta v3/i }),
    );

    expect(
      await screen.findByRole("heading", { name: /revisando proposta/i }),
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(feedbackCalls).toHaveLength(1);
      expect(feedbackCalls[0]).toContain("Adicionar testes de concorrência");
    });
  });

  it("permite aprovar proposta DRAFT (enfileirando síntese) e criar fork de briefing", async () => {
    clearAllTrackedJobs();
    const user = userEvent.setup();
    const approvedCalls: string[] = [];
    const forkCalls: string[] = [];

    const forkedBriefing: Briefing = {
      ...MOCK_BRIEFING,
      id: "66666666-6666-4666-8666-666666666666",
      parent_briefing_id: MOCK_BRIEFING.id,
      topic: "FastAPI Async + GraphQL",
    };

    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      const method = init?.method ?? "GET";

      if (url.endsWith("/api/v1/auth/me")) return jsonResponse(MOCK_USER);
      if (url.endsWith("/api/v1/briefings") && method === "GET") {
        return jsonResponse([MOCK_BRIEFING]);
      }
      if (url.endsWith(`/api/v1/briefings/${MOCK_BRIEFING.id}`)) {
        return jsonResponse(MOCK_BRIEFING);
      }
      if (url.endsWith(`/api/v1/briefings/${forkedBriefing.id}`)) {
        return jsonResponse(forkedBriefing);
      }
      if (url.endsWith(`/api/v1/briefings/${MOCK_BRIEFING.id}/proposals`)) {
        return jsonResponse([MOCK_PROPOSAL_V2]);
      }
      if (
        url.endsWith(
          `/api/v1/briefings/${MOCK_BRIEFING.id}/proposals/2/approve`,
        ) &&
        method === "POST"
      ) {
        approvedCalls.push(url);
        return jsonResponse(
          {
            briefing: { ...MOCK_BRIEFING, status: "APPROVED" },
            proposal: { ...MOCK_PROPOSAL_V2, status: "APPROVED" },
            job: {
              ...MOCK_JOB,
              id: "77777777-7777-4777-8777-777777777777",
              job_type: "SYNTHESIZE_PATH",
              target_type: "PROPOSAL_VERSION",
              target_id: MOCK_PROPOSAL_V2.id,
            },
          },
          202,
        );
      }
      if (
        url.endsWith(`/api/v1/briefings/${MOCK_BRIEFING.id}/fork`) &&
        method === "POST"
      ) {
        forkCalls.push(String(init?.body ?? "{}"));
        return jsonResponse(
          {
            briefing: forkedBriefing,
            job: {
              ...MOCK_JOB,
              id: "88888888-8888-4888-8888-888888888888",
              target_id: forkedBriefing.id,
            },
          },
          202,
        );
      }
      if (url.includes("/api/v1/jobs/")) {
        return jsonResponse({
          ...MOCK_JOB,
          job_type: url.includes("7777")
            ? "SYNTHESIZE_PATH"
            : "INITIAL_PROPOSAL",
        });
      }
      return jsonResponse({ detail: "Not mocked" }, 404);
    });

    // 1. Testa Fork com override
    const firstRender = renderAppAt(`/briefings/${MOCK_BRIEFING.id}/proposals`);
    await screen.findByRole("heading", {
      name: /análise e validação do escopo/i,
    });
    await user.click(screen.getByRole("button", { name: /derivar \(fork\)/i }));
    const topicInput = await screen.findByLabelText(/^tema$/i);
    await user.clear(topicInput);
    await user.type(topicInput, "FastAPI Async + GraphQL");
    await user.click(
      screen.getByRole("button", { name: /criar fork e gerar v1/i }),
    );

    expect(
      await screen.findByRole("heading", { name: /gerando proposta v1/i }),
    ).toBeInTheDocument();
    expect(forkCalls[0]).toContain("FastAPI Async + GraphQL");

    firstRender.unmount();

    // 2. Testa Aprovação disparando síntese
    renderAppAt(`/briefings/${MOCK_BRIEFING.id}/proposals`);
    await screen.findByRole("heading", {
      name: /análise e validação do escopo/i,
    });
    await user.click(
      screen.getByRole("button", { name: /aprovar e gerar trilha/i }),
    );

    expect(
      await screen.findByRole("heading", {
        name: /sintetizando trilha congelada/i,
      }),
    ).toBeInTheDocument();
    expect(approvedCalls).toHaveLength(1);
  });
});
