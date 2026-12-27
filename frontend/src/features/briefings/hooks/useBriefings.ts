import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  approveProposal,
  briefingQueryKeys,
  createBriefing,
  forkBriefing,
  getBriefing,
  listBriefings,
  listProposals,
  submitProposalFeedback,
} from "@/features/briefings/api/briefings-api";
import { registerActiveJob } from "@/features/jobs/lib/active-jobs-store";
import type {
  CreateBriefingRequest,
  ForkBriefingRequest,
} from "@/lib/types";

export function useBriefings() {
  return useQuery({
    queryKey: briefingQueryKeys.list(),
    queryFn: listBriefings,
  });
}

export function useBriefing(briefingId: string | undefined) {
  return useQuery({
    queryKey: briefingQueryKeys.detail(briefingId ?? ""),
    queryFn: () => getBriefing(briefingId!),
    enabled: Boolean(briefingId),
  });
}

export function useBriefingProposals(briefingId: string | undefined) {
  return useQuery({
    queryKey: briefingQueryKeys.proposals(briefingId ?? ""),
    queryFn: () => listProposals(briefingId!),
    enabled: Boolean(briefingId),
  });
}

export function useCreateBriefingMutation() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (payload: CreateBriefingRequest) => createBriefing(payload),
    onSuccess: (data) => {
      registerActiveJob(data.job, data.briefing.id);
      queryClient.setQueryData(
        briefingQueryKeys.detail(data.briefing.id),
        data.briefing,
      );
      void queryClient.invalidateQueries({ queryKey: briefingQueryKeys.list() });
    },
  });
}

export function useForkBriefingMutation(sourceBriefingId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (overrides?: ForkBriefingRequest) =>
      forkBriefing(sourceBriefingId, overrides),
    onSuccess: (data) => {
      registerActiveJob(data.job, data.briefing.id);
      queryClient.setQueryData(
        briefingQueryKeys.detail(data.briefing.id),
        data.briefing,
      );
      void queryClient.invalidateQueries({ queryKey: briefingQueryKeys.list() });
    },
  });
}

export function useSubmitFeedbackMutation(briefingId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      versionNumber,
      userFeedback,
    }: {
      versionNumber: number;
      userFeedback: string;
    }) => submitProposalFeedback(briefingId, versionNumber, userFeedback),
    onSuccess: (data) => {
      registerActiveJob(data.job, briefingId);
      void queryClient.invalidateQueries({
        queryKey: briefingQueryKeys.proposals(briefingId),
      });
    },
  });
}

export function useApproveProposalMutation(briefingId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (versionNumber: number) =>
      approveProposal(briefingId, versionNumber),
    onSuccess: (data) => {
      registerActiveJob(data.job, briefingId);
      queryClient.setQueryData(
        briefingQueryKeys.detail(briefingId),
        data.briefing,
      );
      void queryClient.invalidateQueries({
        queryKey: briefingQueryKeys.proposals(briefingId),
      });
      void queryClient.invalidateQueries({ queryKey: briefingQueryKeys.list() });
    },
  });
}
