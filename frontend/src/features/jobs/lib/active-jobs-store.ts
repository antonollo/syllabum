import type { JobRun, JobType } from "@/lib/types";

const STORAGE_KEY = "syllabum:active-jobs:v1";

export interface TrackedJobEntry {
  jobId: string;
  jobType: JobType;
  targetId: string;
  briefingId?: string;
  createdAt: string;
}

type TrackedJobsMap = Record<string, TrackedJobEntry>;

function readMap(): TrackedJobsMap {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as unknown;
    if (typeof parsed !== "object" || parsed === null) return {};
    return parsed as TrackedJobsMap;
  } catch {
    return {};
  }
}

function writeMap(map: TrackedJobsMap): void {
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(map));
  } catch {
    // Ignora falhas de storage em contextos restritos
  }
}

/**
 * Registra um job recém-enfileirado (`202 Accepted`) em `sessionStorage` para que
 * o usuário possa sair da tela de processamento e retornar sem perder o `job_id`.
 */
export function registerActiveJob(
  job: Pick<JobRun, "id" | "job_type" | "target_id" | "created_at">,
  briefingId?: string,
): void {
  const map = readMap();
  const entry: TrackedJobEntry = {
    jobId: job.id,
    jobType: job.job_type,
    targetId: job.target_id,
    briefingId: briefingId ?? (job.job_type !== "SYNTHESIZE_PATH" ? job.target_id : undefined),
    createdAt: job.created_at,
  };
  map[job.id] = entry;
  writeMap(map);
}

export function getTrackedJobById(jobId: string): TrackedJobEntry | null {
  const map = readMap();
  return map[jobId] ?? null;
}

export function getActiveJobForBriefing(
  briefingId: string,
): TrackedJobEntry | null {
  const entries = Object.values(readMap()).filter(
    (entry) => entry.briefingId === briefingId || entry.targetId === briefingId,
  );
  if (entries.length === 0) return null;
  entries.sort((a, b) => b.createdAt.localeCompare(a.createdAt));
  return entries[0];
}

export function clearTrackedJob(jobId: string): void {
  const map = readMap();
  if (!(jobId in map)) return;
  delete map[jobId];
  writeMap(map);
}

export function clearAllTrackedJobs(): void {
  try {
    window.sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // noop
  }
}
