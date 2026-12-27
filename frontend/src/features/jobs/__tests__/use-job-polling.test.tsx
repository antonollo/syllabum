import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { briefingQueryKeys } from "@/features/briefings/api/briefings-api";
import {
  invalidateQueriesForCompletedJob,
  resolvePollingInterval,
  useJobPolling,
} from "@/features/jobs/hooks/useJobPolling";
import {
  clearAllTrackedJobs,
  getTrackedJobById,
  registerActiveJob,
} from "@/features/jobs/lib/active-jobs-store";
import { learningPathQueryKeys } from "@/features/learning-paths/api/learning-paths-api";
import type { JobRun } from "@/lib/types";

function buildJob(overrides: Partial<JobRun> = {}): JobRun {
  return {
    id: "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    job_type: "INITIAL_PROPOSAL",
    target_type: "BRIEFING",
    target_id: "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
    status: "RUNNING",
    current_step: "Mapeando fontes abertas",
    result_id: null,
    error_message: null,
    created_at: "2026-12-27T10:00:00Z",
    started_at: "2026-12-27T10:00:01Z",
    finished_at: null,
    ...overrides,
  };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("useJobPolling — Co-implementação (Task 6.2)", () => {
  it("resolvePollingInterval mantém polling em undefined/QUEUED/RUNNING e retorna false em SUCCEEDED/FAILED", () => {
    expect(resolvePollingInterval(undefined, 1500)).toBe(1500);
    expect(resolvePollingInterval(buildJob({ status: "QUEUED" }), 1500)).toBe(
      1500,
    );
    expect(resolvePollingInterval(buildJob({ status: "RUNNING" }), 1500)).toBe(
      1500,
    );
    expect(
      resolvePollingInterval(buildJob({ status: "SUCCEEDED" }), 1500),
    ).toBe(false);
    expect(resolvePollingInterval(buildJob({ status: "FAILED" }), 1500)).toBe(
      false,
    );
  });

  it("invalidateQueriesForCompletedJob invalida briefings em propostas e também learning-paths em síntese", async () => {
    const queryClient = new QueryClient();
    const invalidateSpy = vi.spyOn(queryClient, "invalidateQueries");

    // Job ainda RUNNING ou FAILED não deve invalidar nada
    await invalidateQueriesForCompletedJob(
      queryClient,
      buildJob({ status: "FAILED", job_type: "INITIAL_PROPOSAL" }),
    );
    expect(invalidateSpy).not.toHaveBeenCalled();

    // INITIAL_PROPOSAL concluído invalida briefings
    await invalidateQueriesForCompletedJob(
      queryClient,
      buildJob({ status: "SUCCEEDED", job_type: "INITIAL_PROPOSAL" }),
    );
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: briefingQueryKeys.all,
    });
    expect(invalidateSpy).not.toHaveBeenCalledWith({
      queryKey: learningPathQueryKeys.all,
    });

    invalidateSpy.mockClear();

    // SYNTHESIZE_PATH concluído invalida briefings e learning-paths
    await invalidateQueriesForCompletedJob(
      queryClient,
      buildJob({
        status: "SUCCEEDED",
        job_type: "SYNTHESIZE_PATH",
        target_type: "PROPOSAL_VERSION",
      }),
    );
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: briefingQueryKeys.all,
    });
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: learningPathQueryKeys.all,
    });
  });

  it("faz polling até SUCCEEDED, interrompe novas chamadas, invalida cache, limpa tracking e chama onSucceeded uma única vez", async () => {
    clearAllTrackedJobs();
    const runningJob = buildJob({ status: "RUNNING" });
    const succeededJob = buildJob({
      status: "SUCCEEDED",
      current_step: "Concluído",
      result_id: "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
      finished_at: "2026-12-27T10:00:05Z",
    });

    registerActiveJob(runningJob, runningJob.target_id);

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(jsonResponse(runningJob))
      .mockResolvedValueOnce(jsonResponse(succeededJob));

    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    const invalidateSpy = vi.spyOn(queryClient, "invalidateQueries");
    const onSucceeded = vi.fn();

    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );

    const { result } = renderHook(
      () =>
        useJobPolling(runningJob.id, {
          intervalMs: 40,
          onSucceeded,
        }),
      { wrapper },
    );

    await waitFor(() => {
      expect(result.current.isSucceeded).toBe(true);
    });

    expect(onSucceeded).toHaveBeenCalledTimes(1);
    expect(onSucceeded).toHaveBeenCalledWith(succeededJob);
    expect(invalidateSpy).toHaveBeenCalledWith({
      queryKey: briefingQueryKeys.all,
    });
    expect(getTrackedJobById(runningJob.id)).toBeNull();

    // Aguarda mais que 2 intervalos para confirmar que o polling realmente parou
    await new Promise((resolve) => setTimeout(resolve, 120));
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
