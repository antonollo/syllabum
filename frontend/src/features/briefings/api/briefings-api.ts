import { apiRequest } from "@/lib/api-client";
import type {
  ApproveProposalResponse,
  Briefing,
  BriefingWithJobResponse,
  CreateBriefingRequest,
  ForkBriefingRequest,
  JobAcceptedResponse,
  ProposalVersion,
} from "@/lib/types";

export const briefingQueryKeys = {
  all: ["briefings"] as const,
  list: () => ["briefings", "list"] as const,
  detail: (briefingId: string) => ["briefings", "detail", briefingId] as const,
  proposals: (briefingId: string) =>
    ["briefings", "proposals", briefingId] as const,
};

export function listBriefings(): Promise<Briefing[]> {
  return apiRequest<Briefing[]>("/api/v1/briefings");
}

export function getBriefing(briefingId: string): Promise<Briefing> {
  return apiRequest<Briefing>(`/api/v1/briefings/${briefingId}`);
}

export function createBriefing(
  payload: CreateBriefingRequest,
): Promise<BriefingWithJobResponse> {
  return apiRequest<BriefingWithJobResponse>("/api/v1/briefings", {
    method: "POST",
    body: payload,
  });
}

export function forkBriefing(
  briefingId: string,
  payload?: ForkBriefingRequest,
): Promise<BriefingWithJobResponse> {
  const hasOverrides = payload && Object.keys(payload).length > 0;
  return apiRequest<BriefingWithJobResponse>(
    `/api/v1/briefings/${briefingId}/fork`,
    {
      method: "POST",
      body: hasOverrides ? payload : undefined,
    },
  );
}

export function listProposals(briefingId: string): Promise<ProposalVersion[]> {
  return apiRequest<ProposalVersion[]>(
    `/api/v1/briefings/${briefingId}/proposals`,
  );
}

export function submitProposalFeedback(
  briefingId: string,
  versionNumber: number,
  userFeedback: string,
): Promise<JobAcceptedResponse> {
  return apiRequest<JobAcceptedResponse>(
    `/api/v1/briefings/${briefingId}/proposals/${versionNumber}/feedback`,
    {
      method: "POST",
      body: { user_feedback: userFeedback },
    },
  );
}

export function approveProposal(
  briefingId: string,
  versionNumber: number,
): Promise<ApproveProposalResponse> {
  return apiRequest<ApproveProposalResponse>(
    `/api/v1/briefings/${briefingId}/proposals/${versionNumber}/approve`,
    {
      method: "POST",
    },
  );
}
