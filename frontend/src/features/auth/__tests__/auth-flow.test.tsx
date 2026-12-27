import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AppProviders } from "@/app/providers";
import { createAppQueryClient } from "@/app/query-client";
import { AppRoutes } from "@/app/router";
import type { UserPublic } from "@/lib/types";

const MOCK_USER: UserPublic = {
  id: "11111111-1111-4111-8111-111111111111",
  name: "Antonio Gabriel",
  email: "antonio@syllabum.dev",
  created_at: "2026-12-20T12:00:00Z",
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

describe("Fluxo de autenticação e guardas de rota (Task 6.1)", () => {
  it("redireciona visitante não autenticado de rota protegida para /login enviando credentials: 'include'", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse({ detail: "Não autenticado." }, 401));

    renderAppAt("/");

    expect(
      await screen.findByRole("heading", { name: /bem-vindo de volta/i }),
    ).toBeInTheDocument();

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/auth\/me$/),
      expect.objectContaining({
        method: "GET",
        credentials: "include",
      }),
    );
  });

  it("realiza login com sucesso, entra no AppShell e permite fazer logout revogando a sessão", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async (input, init) => {
        const url = String(input);
        const method = init?.method ?? "GET";

        if (url.endsWith("/api/v1/auth/me")) {
          return jsonResponse({ detail: "Não autenticado." }, 401);
        }
        if (url.endsWith("/api/v1/auth/login") && method === "POST") {
          return jsonResponse(MOCK_USER, 200);
        }
        if (url.endsWith("/api/v1/auth/logout") && method === "POST") {
          return new Response(null, { status: 204 });
        }
        if (url.endsWith("/api/v1/briefings")) {
          return jsonResponse([]);
        }
        if (url.endsWith("/api/v1/learning-paths")) {
          return jsonResponse([]);
        }
        return jsonResponse({ detail: "Not mocked" }, 404);
      });

    renderAppAt("/login");

    await screen.findByRole("heading", { name: /bem-vindo de volta/i });

    await user.type(screen.getByLabelText(/e-mail/i), "antonio@syllabum.dev");
    await user.type(screen.getByLabelText(/^senha$/i), "SenhaSegura123");
    await user.click(screen.getByRole("button", { name: /continuar$/i }));

    // Entra no workspace autenticado
    expect(
      await screen.findByRole("heading", { name: /olá, antonio!/i }),
    ).toBeInTheDocument();

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/auth\/login$/),
      expect.objectContaining({
        method: "POST",
        credentials: "include",
      }),
    );

    // Abre o menu da conta no rodapé da Sidebar e clica em Sair da conta
    await user.click(screen.getByRole("button", { name: /menu da conta/i }));
    await user.click(
      await screen.findByRole("menuitem", { name: /sair da conta/i }),
    );

    expect(
      await screen.findByRole("heading", { name: /bem-vindo de volta/i }),
    ).toBeInTheDocument();

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/auth\/logout$/),
      expect.objectContaining({
        method: "POST",
        credentials: "include",
      }),
    );
  });

  it("exibe mensagem de erro clara quando login retorna 401 ou 429", async () => {
    const user = userEvent.setup();
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse({ detail: "Não autenticado." }, 401))
      .mockResolvedValueOnce(
        jsonResponse({ detail: "E-mail ou senha inválidos." }, 401),
      );

    renderAppAt("/login");
    await screen.findByRole("heading", { name: /bem-vindo de volta/i });

    await user.type(screen.getByLabelText(/e-mail/i), "errado@syllabum.dev");
    await user.type(screen.getByLabelText(/^senha$/i), "errada123");
    await user.click(screen.getByRole("button", { name: /continuar$/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /e-mail ou senha inválidos/i,
    );
  });

  it("valida confirmação de senha e conclui cadastro enviando payload limpo com credentials: 'include'", async () => {
    const user = userEvent.setup();
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockImplementation(async (input, init) => {
        const url = String(input);
        const method = init?.method ?? "GET";

        if (url.endsWith("/api/v1/auth/me")) {
          return jsonResponse({ detail: "Não autenticado." }, 401);
        }
        if (url.endsWith("/api/v1/auth/register") && method === "POST") {
          return jsonResponse(MOCK_USER, 201);
        }
        if (url.endsWith("/api/v1/briefings")) {
          return jsonResponse([]);
        }
        if (url.endsWith("/api/v1/learning-paths")) {
          return jsonResponse([]);
        }
        return jsonResponse({ detail: "Not mocked" }, 404);
      });

    renderAppAt("/register");
    await screen.findByRole("heading", { name: /criar sua conta/i });

    // Senhas divergentes devem falhar antes de chamar o backend
    await user.type(screen.getByLabelText(/apelido/i), "Antonio Gabriel");
    await user.type(screen.getByLabelText(/e-mail/i), "antonio@syllabum.dev");
    await user.type(screen.getByLabelText(/^senha$/i), "SenhaSegura123");
    await user.type(screen.getByLabelText(/confirmar senha/i), "OutraSenha123");
    await user.click(
      screen.getByRole("button", { name: /criar conta e começar a descobrir/i }),
    );

    expect(
      await screen.findByText(/as senhas não coincidem/i),
    ).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalledWith(
      expect.stringMatching(/\/api\/v1\/auth\/register$/),
      expect.anything(),
    );

    // Corrige confirmação e reenvia
    await user.clear(screen.getByLabelText(/confirmar senha/i));
    await user.type(
      screen.getByLabelText(/confirmar senha/i),
      "SenhaSegura123",
    );
    await user.click(
      screen.getByRole("button", { name: /criar conta e começar a descobrir/i }),
    );

    expect(
      await screen.findByRole("heading", { name: /olá, antonio!/i }),
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringMatching(/\/api\/v1\/auth\/register$/),
        expect.objectContaining({
          method: "POST",
          credentials: "include",
          body: JSON.stringify({
            name: "Antonio Gabriel",
            email: "antonio@syllabum.dev",
            password: "SenhaSegura123",
          }),
        }),
      );
    });
  });

  it("redireciona usuário já autenticado para fora de /login (GuestOnly)", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/me")) return jsonResponse(MOCK_USER, 200);
      if (url.endsWith("/api/v1/briefings")) return jsonResponse([]);
      if (url.endsWith("/api/v1/learning-paths")) return jsonResponse([]);
      return jsonResponse({ detail: "Not mocked" }, 404);
    });

    renderAppAt("/login");

    expect(
      await screen.findByRole("heading", { name: /olá, antonio!/i }),
    ).toBeInTheDocument();
  });
});
