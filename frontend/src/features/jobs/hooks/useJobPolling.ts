import {
  type QueryClient,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { briefingQueryKeys } from "@/features/briefings/api/briefings-api";
import { fetchJobRun, jobQueryKeys } from "@/features/jobs/api/jobs-api";
import { clearTrackedJob } from "@/features/jobs/lib/active-jobs-store";
import { learningPathQueryKeys } from "@/features/learning-paths/api/learning-paths-api";
import type { JobRun } from "@/lib/types";

export const DEFAULT_POLL_INTERVAL_MS = 1500;

export interface UseJobPollingOptions {
  intervalMs?: number;
  onSucceeded?: (job: JobRun) => void;
  onFailed?: (job: JobRun) => void;
}

export function resolvePollingInterval(
  job: JobRun | undefined,
  intervalMs: number,
): number | false {
  if (job?.status === "SUCCEEDED" || job?.status === "FAILED") {
    return false;
  }
  return intervalMs;
}

export async function invalidateQueriesForCompletedJob(
  queryClient: QueryClient,
  job: JobRun,
): Promise<void> {
  if (job.status !== "SUCCEEDED") {
    return;
  }
  if (
    job.job_type === "INITIAL_PROPOSAL" ||
    job.job_type === "FEEDBACK_REVISION"
  ) {
    await queryClient.invalidateQueries({ queryKey: briefingQueryKeys.all });
  }
  if (job.job_type === "SYNTHESIZE_PATH") {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: briefingQueryKeys.all }),
      queryClient.invalidateQueries({ queryKey: learningPathQueryKeys.all }),
    ]);
  }
}

export function useJobPolling(
  jobId: string | undefined,
  options: UseJobPollingOptions = {},
) {
  const {
    intervalMs = DEFAULT_POLL_INTERVAL_MS,
    onSucceeded,
    onFailed,
  } = options;

  const queryClient = useQueryClient();
  const onSucceededRef = useRef(onSucceeded);
  const onFailedRef = useRef(onFailed);
  const handledTerminalKeyRef = useRef<string | null>(null);

  useEffect(() => {
    onSucceededRef.current = onSucceeded;
    onFailedRef.current = onFailed;
  }, [onSucceeded, onFailed]);

  const query = useQuery<JobRun>({
    queryKey: jobQueryKeys.detail(jobId ?? ""),
    queryFn: () => fetchJobRun(jobId!),
    enabled: Boolean(jobId),
    retry: false,
    refetchInterval: (q) => resolvePollingInterval(q.state.data, intervalMs),
    refetchIntervalInBackground: false,
  });

  const job = query.data;

  useEffect(() => {
    if (!job) return;
    if (job.status !== "SUCCEEDED" && job.status !== "FAILED") return;

    const terminalKey = `${job.id}:${job.status}`;
    if (handledTerminalKeyRef.current === terminalKey) return;
    handledTerminalKeyRef.current = terminalKey;

    clearTrackedJob(job.id);

    if (job.status === "SUCCEEDED") {
      void invalidateQueriesForCompletedJob(queryClient, job).then(() => {
        onSucceededRef.current?.(job);
      });
      return;
    }

    onFailedRef.current?.(job);
  }, [job, queryClient]);

  const isActive =
    job === undefined
      ? Boolean(jobId) && !query.isError
      : job.status === "QUEUED" || job.status === "RUNNING";

  return {
    ...query,
    job,
    isActive,
    isSucceeded: job?.status === "SUCCEEDED",
    isFailed: job?.status === "FAILED",
  };
}
