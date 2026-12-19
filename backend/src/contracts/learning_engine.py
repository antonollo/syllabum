"""Port interface decoupling Product workflows from the AI Engine implementation."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable

from contracts.briefing import BriefingInput
from contracts.learning_path import SynthesizedLearningPath
from contracts.proposal import FeedbackInput, FeedbackRevisionOutput, ProposalPayload

StepReporter = Callable[[str], Awaitable[None]]


@runtime_checkable
class LearningEnginePort(Protocol):
    """Formal async port fulfilled by FakeLearningEngineAdapter (Phase 1) and AI Engine (Phase 2)."""

    async def generate_initial_proposal(
        self,
        briefing: BriefingInput,
        *,
        on_step: StepReporter | None = None,
    ) -> ProposalPayload:
        """Generate the initial syllabus proposal (v1) for a structured briefing."""
        ...

    async def revise_proposal_with_feedback(
        self,
        briefing: BriefingInput,
        feedback: FeedbackInput,
        *,
        on_step: StepReporter | None = None,
    ) -> FeedbackRevisionOutput:
        """Classify feedback route (LOCAL | TARGETED | DEEP_RESEARCH) and produce vN+1."""
        ...

    async def synthesize_learning_path(
        self,
        briefing: BriefingInput,
        approved_proposal: ProposalPayload,
        *,
        on_step: StepReporter | None = None,
    ) -> SynthesizedLearningPath:
        """Synthesize the frozen Contextual Bridge learning path from an approved proposal."""
        ...
