"""Contract tests verifying `FakeLearningEngineAdapter` against `LearningEnginePort`."""

from __future__ import annotations

import pytest

from ai_engine import FakeLearningEngineAdapter
from contracts import (
    ActivityItem,
    BriefingInput,
    CuratedReferenceResource,
    FeedbackInput,
    FeedbackRoute,
    IngestedSourceResource,
    ItemType,
    LearningEnginePort,
    MilestoneItem,
    ProjectScale,
    ProposalPayload,
    ResourceKind,
    StudyItem,
    SynthesizedLearningPath,
)


def _make_briefing(scale: ProjectScale = ProjectScale.MEDIUM) -> BriefingInput:
    return BriefingInput(
        topic="FastAPI e Redis com ARQ",
        practical_goal="Criar API assíncrona com fila de jobs e polling de progresso",
        prior_knowledge="Python intermediário e HTTP básico",
        stack_context="Python 3.12, FastAPI, PostgreSQL, Redis, Docker",
        project_scale=scale,
    )


def test_fake_adapter_conforms_to_learning_engine_port() -> None:
    adapter = FakeLearningEngineAdapter()
    assert isinstance(adapter, LearningEnginePort)


@pytest.mark.asyncio
async def test_initial_proposal_is_deterministic_scale_aware_and_reports_steps() -> None:
    adapter = FakeLearningEngineAdapter()
    briefing = _make_briefing(ProjectScale.MEDIUM)
    steps: list[str] = []

    async def capture(step: str) -> None:
        steps.append(step)

    proposal_a = await adapter.generate_initial_proposal(briefing, on_step=capture)
    proposal_b = await adapter.generate_initial_proposal(briefing)

    assert isinstance(proposal_a, ProposalPayload)
    assert proposal_a == proposal_b
    assert len(steps) >= 3
    assert len(proposal_a.sections) == 3
    assert any(
        s.source_kind is ResourceKind.INGESTED_SOURCE
        for s in proposal_a.mapped_sources
    )
    assert any(
        s.source_kind is ResourceKind.CURATED_REFERENCE
        for s in proposal_a.mapped_sources
    )
    assert len(proposal_a.explicit_exclusions) >= 1

    small_proposal = await adapter.generate_initial_proposal(
        _make_briefing(ProjectScale.SMALL)
    )
    large_proposal = await adapter.generate_initial_proposal(
        _make_briefing(ProjectScale.LARGE)
    )
    assert len(small_proposal.sections) == 2
    assert len(large_proposal.sections) == 4


@pytest.mark.asyncio
async def test_feedback_revision_covers_all_three_routes_deterministically() -> None:
    adapter = FakeLearningEngineAdapter()
    briefing = _make_briefing(ProjectScale.SMALL)
    v1 = await adapter.generate_initial_proposal(briefing)

    # 1. LOCAL route: preserves mapped_sources, refines summary locally
    local_steps: list[str] = []
    local_out = await adapter.revise_proposal_with_feedback(
        briefing,
        FeedbackInput(
            previous_proposal=v1,
            user_feedback="Deixe os títulos das seções mais diretos e objetivos.",
            previous_version_number=1,
        ),
        on_step=lambda s: _append_async(local_steps, s),
    )
    assert local_out.route_taken is FeedbackRoute.LOCAL
    assert local_out.proposal.mapped_sources == v1.mapped_sources
    assert "Deixe os títulos" in local_out.proposal.project_summary
    assert len(local_steps) >= 3

    # 2. TARGETED route: appends targeted item and source without replacing base sources
    targeted_out = await adapter.revise_proposal_with_feedback(
        briefing,
        FeedbackInput(
            previous_proposal=v1,
            user_feedback="Por favor, incluir configuração do builder Vite e Docker Compose.",
            previous_version_number=1,
        ),
    )
    assert targeted_out.route_taken is FeedbackRoute.TARGETED
    assert len(targeted_out.proposal.mapped_sources) == len(v1.mapped_sources) + 1
    assert (
        len(targeted_out.proposal.sections[0].planned_items)
        == len(v1.sections[0].planned_items) + 1
    )

    # 3. DEEP_RESEARCH route: replaces mapped_sources and restructures sections
    deep_out = await adapter.revise_proposal_with_feedback(
        briefing,
        FeedbackInput(
            previous_proposal=v1,
            user_feedback="Quero mudar o foco para gRPC em Go e rejeitar as fontes atuais.",
            previous_version_number=1,
        ),
    )
    assert deep_out.route_taken is FeedbackRoute.DEEP_RESEARCH
    assert deep_out.proposal.mapped_sources != v1.mapped_sources
    assert deep_out.proposal.sections != v1.sections

    # Determinism check across repeated invocation
    deep_out_repeat = await adapter.revise_proposal_with_feedback(
        briefing,
        FeedbackInput(
            previous_proposal=v1,
            user_feedback="Quero mudar o foco para gRPC em Go e rejeitar as fontes atuais.",
            previous_version_number=1,
        ),
    )
    assert deep_out == deep_out_repeat


@pytest.mark.asyncio
async def test_synthesize_learning_path_preserves_order_and_contextual_bridge() -> None:
    adapter = FakeLearningEngineAdapter()
    briefing = _make_briefing(ProjectScale.SMALL)
    approved = await adapter.generate_initial_proposal(briefing)
    steps: list[str] = []

    synthesized = await adapter.synthesize_learning_path(
        briefing,
        approved,
        on_step=lambda s: _append_async(steps, s),
    )

    assert isinstance(synthesized, SynthesizedLearningPath)
    assert len(synthesized.sections) == len(approved.sections)
    assert len(steps) >= len(approved.sections) + 2

    for sec_plan, sec_synth in zip(
        approved.sections, synthesized.sections, strict=True
    ):
        assert sec_synth.order_index == sec_plan.order_index
        assert sec_synth.title == sec_plan.title
        assert len(sec_synth.items) == len(sec_plan.planned_items)

        for item_plan, item_synth in zip(
            sec_plan.planned_items, sec_synth.items, strict=True
        ):
            assert item_synth.order_index == item_plan.order_index
            assert item_synth.item_type == item_plan.item_type
            if item_plan.item_type is ItemType.STUDY:
                assert isinstance(item_synth, StudyItem)
                assert any(
                    isinstance(r, IngestedSourceResource) for r in item_synth.resources
                )
                assert any(
                    isinstance(r, CuratedReferenceResource) for r in item_synth.resources
                )
            elif item_plan.item_type is ItemType.ACTIVITY:
                assert isinstance(item_synth, ActivityItem)
                assert len(item_synth.verification_criteria) >= 1
            else:
                assert isinstance(item_synth, MilestoneItem)
                assert len(item_synth.acceptance_criteria) >= 1


async def _append_async(target: list[str], value: str) -> None:
    target.append(value)
