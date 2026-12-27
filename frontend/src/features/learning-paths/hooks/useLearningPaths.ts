import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  archiveLearningPath,
  getLearningPath,
  learningPathQueryKeys,
  listLearningPaths,
  updateSectionItemProgress,
} from "@/features/learning-paths/api/learning-paths-api";
import type { UpdateItemProgressRequest } from "@/lib/types";

export function useLearningPaths(briefingId?: string) {
  return useQuery({
    queryKey: learningPathQueryKeys.list(briefingId),
    queryFn: () => listLearningPaths(briefingId),
  });
}

export function useLearningPath(pathId: string | undefined) {
  return useQuery({
    queryKey: learningPathQueryKeys.detail(pathId ?? ""),
    queryFn: () => getLearningPath(pathId!),
    enabled: Boolean(pathId),
  });
}

export function useUpdateItemProgressMutation(pathId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      itemId,
      payload,
    }: {
      itemId: string;
      payload: UpdateItemProgressRequest;
    }) => updateSectionItemProgress(pathId, itemId, payload),
    onSuccess: (updatedPath) => {
      // Server-Driven Cache Update: o PATCH já devolve o snapshot completo com
      // desbloqueios/re-bloqueios sequenciais e eventual transição para COMPLETED.
      queryClient.setQueryData(
        learningPathQueryKeys.detail(pathId),
        updatedPath,
      );
      void queryClient.invalidateQueries({
        queryKey: learningPathQueryKeys.list(),
      });
    },
  });
}

export function useArchiveLearningPathMutation(pathId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => archiveLearningPath(pathId),
    onSuccess: (archivedPath) => {
      queryClient.setQueryData(
        learningPathQueryKeys.detail(pathId),
        archivedPath,
      );
      void queryClient.invalidateQueries({
        queryKey: learningPathQueryKeys.list(),
      });
    },
  });
}
