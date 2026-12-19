"""Pure domain definitions for asynchronous job lifecycle and concurrency."""

from __future__ import annotations

from enum import StrEnum
import uuid


class JobStatus(StrEnum):
    """Lifecycle states of an asynchronous background job run."""

    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class JobType(StrEnum):
    """Supported long-running background operations."""

    INITIAL_PROPOSAL = "INITIAL_PROPOSAL"
    FEEDBACK_REVISION = "FEEDBACK_REVISION"
    SYNTHESIZE_PATH = "SYNTHESIZE_PATH"


class JobTargetType(StrEnum):
    """Resource categories targeted by concurrency locks and job runs."""

    BRIEFING = "BRIEFING"
    PROPOSAL_VERSION = "PROPOSAL_VERSION"


ACTIVE_JOB_STATUSES: frozenset[JobStatus] = frozenset(
    {JobStatus.QUEUED, JobStatus.RUNNING}
)
TERMINAL_JOB_STATUSES: frozenset[JobStatus] = frozenset(
    {JobStatus.SUCCEEDED, JobStatus.FAILED}
)


class JobDomainError(Exception):
    """Base error for asynchronous job domain failures."""


class JobNotFoundError(JobDomainError):
    """Raised when a job does not exist or is not accessible to the caller."""

    def __init__(self, job_id: uuid.UUID) -> None:
        self.job_id = job_id
        super().__init__(f"Job '{job_id}' was not found.")


class JobConflictError(JobDomainError):
    """Raised when a concurrent active job already holds the lock for a target."""

    def __init__(
        self,
        *,
        target_type: JobTargetType,
        target_id: uuid.UUID,
        active_job_id: str | None = None,
    ) -> None:
        self.target_type = target_type
        self.target_id = target_id
        self.active_job_id = active_job_id
        super().__init__(
            f"An active job is already running for {target_type.value}:{target_id}."
        )
