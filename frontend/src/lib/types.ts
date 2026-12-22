/**
 * Contratos TypeScript espelhando os schemas Pydantic do Backend (`/api/v1`).
 * Compatível com `verbatimModuleSyntax` e `erasableSyntaxOnly` (sem `enum` TS).
 */

export type ProjectScale = "SMALL" | "MEDIUM" | "LARGE";
export type ItemType = "STUDY" | "ACTIVITY" | "MILESTONE";
export type FeedbackRoute = "LOCAL" | "TARGETED" | "DEEP_RESEARCH";
export type ResourceKind = "INGESTED_SOURCE" | "CURATED_REFERENCE";

export type BriefingStatus = "PLANNING" | "APPROVED";
export type ProposalStatus = "DRAFT" | "REJECTED" | "APPROVED";

export type JobStatus = "QUEUED" | "RUNNING" | "SUCCEEDED" | "FAILED";
export type JobType = "INITIAL_PROPOSAL" | "FEEDBACK_REVISION" | "SYNTHESIZE_PATH";
export type JobTargetType = "BRIEFING" | "PROPOSAL_VERSION";

export type LearningPathStatus = "ACTIVE" | "COMPLETED" | "ARCHIVED";
export type ItemProgressStatus = "TODO" | "IN_PROGRESS" | "DONE";
export type SectionLockStatus = "UNLOCKED" | "LOCKED";

/* ---------- Auth ---------- */

export interface UserPublic {
  id: string;
  name: string;
  email: string;
  created_at: string;
}

export interface RegisterRequest {
  name: string;
  email: string;
  password: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

/* ---------- Jobs ---------- */

export interface JobRun {
  id: string;
  job_type: JobType;
  target_type: JobTargetType;
  target_id: string;
  status: JobStatus;
  current_step: string | null;
  result_id: string | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

/* ---------- Briefings & Proposals ---------- */

export interface CreateBriefingRequest {
  topic: string;
  practical_goal: string;
  prior_knowledge: string;
  stack_context: string;
  project_scale: ProjectScale;
  additional_notes?: string | null;
}

export interface ForkBriefingRequest {
  topic?: string;
  practical_goal?: string;
  prior_knowledge?: string;
  stack_context?: string;
  project_scale?: ProjectScale;
  additional_notes?: string | null;
}

export interface Briefing {
  id: string;
  parent_briefing_id: string | null;
  topic: string;
  practical_goal: string;
  prior_knowledge: string;
  stack_context: string;
  project_scale: ProjectScale;
  additional_notes: string | null;
  status: BriefingStatus;
  approved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PlannedItem {
  order_index: number;
  item_type: ItemType;
  title: string;
  objective: string;
}

export interface PlannedSection {
  order_index: number;
  title: string;
  summary: string;
  planned_items: PlannedItem[];
}

export interface MappedSource {
  title: string;
  source_kind: ResourceKind;
  rationale: string;
  url: string | null;
}

export interface ExplicitExclusion {
  topic: string;
  reason: string;
}

export interface ProposalVersion {
  id: string;
  briefing_id: string;
  version_number: number;
  status: ProposalStatus;
  route_taken: FeedbackRoute | null;
  route_rationale: string | null;
  rejection_feedback: string | null;
  project_summary: string;
  sections: PlannedSection[];
  mapped_sources: MappedSource[];
  explicit_exclusions: ExplicitExclusion[];
  created_at: string;
  approved_at: string | null;
  rejected_at: string | null;
}

export interface BriefingWithJobResponse {
  briefing: Briefing;
  job: JobRun;
}

export interface JobAcceptedResponse {
  job: JobRun;
}

export interface ApproveProposalResponse {
  briefing: Briefing;
  proposal: ProposalVersion;
  job: JobRun;
}

/* ---------- Learning Paths (Contextual Bridge) ---------- */

export interface ItemResource {
  id: string;
  order_index: number;
  source_kind: ResourceKind;
  title: string;
  url: string | null;
  provider: string | null;
  recommended_scope: string | null;
  relevance_note: string;
}

export interface ItemProgress {
  status: ItemProgressStatus;
  notes: string | null;
  deliverable_url: string | null;
  completed_at: string | null;
  updated_at: string;
}

export interface SectionItem {
  id: string;
  order_index: number;
  item_type: ItemType;
  title: string;
  conceptual_bridge: string | null;
  instructions: string | null;
  deliverable_description: string | null;
  criteria: string[] | null;
  resources: ItemResource[];
  progress: ItemProgress;
}

export interface PathSection {
  id: string;
  order_index: number;
  title: string;
  summary: string;
  lock_status: SectionLockStatus;
  total_items: number;
  completed_items: number;
  items: SectionItem[];
}

export interface LearningPathSummary {
  id: string;
  briefing_id: string;
  proposal_version_id: string;
  title: string;
  project_specification: string;
  status: LearningPathStatus;
  total_sections: number;
  unlocked_sections: number;
  total_items: number;
  completed_items: number;
  completed_at: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface LearningPathDetail {
  id: string;
  briefing_id: string;
  proposal_version_id: string;
  title: string;
  project_specification: string;
  status: LearningPathStatus;
  total_items: number;
  completed_items: number;
  completed_at: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
  sections: PathSection[];
}

export interface UpdateItemProgressRequest {
  status?: ItemProgressStatus;
  notes?: string | null;
  deliverable_url?: string | null;
}
