import { apiRequest } from "@/lib/api-client";
import type {
  LearningPathDetail,
  LearningPathSummary,
  UpdateItemProgressRequest,
} from "@/lib/types";

export const learningPathQueryKeys = {
  all: ["learning-paths"] as const,
  list: (briefingId?: string) =>
    briefingId
      ? (["learning-paths", "list", briefingId] as const)
      : (["learning-paths", "list"] as const),
  detail: (pathId: string) => ["learning-paths", "detail", pathId] as const,
};

export function listLearningPaths(
  briefingId?: string,
): Promise<LearningPathSummary[]> {
  const query = briefingId
    ? `?briefing_id=${encodeURIComponent(briefingId)}`
    : "";
  return apiRequest<LearningPathSummary[]>(`/api/v1/learning-paths${query}`);
}

export function getLearningPath(pathId: string): Promise<LearningPathDetail> {
  return apiRequest<LearningPathDetail>(`/api/v1/learning-paths/${pathId}`);
}

export function updateSectionItemProgress(
  pathId: string,
  itemId: string,
  payload: UpdateItemProgressRequest,
): Promise<LearningPathDetail> {
  return apiRequest<LearningPathDetail>(
    `/api/v1/learning-paths/${pathId}/items/${itemId}/progress`,
    {
      method: "PATCH",
      body: payload,
    },
  );
}

export function archiveLearningPath(pathId: string): Promise<LearningPathDetail> {
  return apiRequest<LearningPathDetail>(
    `/api/v1/learning-paths/${pathId}/archive`,
    {
      method: "POST",
    },
  );
}
