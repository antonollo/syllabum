import { apiRequest } from "@/lib/api-client";
import type { JobRun } from "@/lib/types";

export const jobQueryKeys = {
  all: ["jobs"] as const,
  detail: (jobId: string) => ["jobs", jobId] as const,
};

export function fetchJobRun(jobId: string): Promise<JobRun> {
  return apiRequest<JobRun>(`/api/v1/jobs/${jobId}`);
}
