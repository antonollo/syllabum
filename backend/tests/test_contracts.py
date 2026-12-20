"""Unit tests verifying strict Pydantic v2 boundary contracts and LearningEnginePort."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from contracts import (
    ActivityItem,
    BriefingInput,
    CuratedReferenceResource,
    ExplicitExclusion,
    FeedbackInput,
    FeedbackRevisionOutput,
    FeedbackRoute,
    IngestedSourceResource,
    ItemType,
    LearningEnginePort,
    MappedSource,
    MilestoneItem,
    PlannedItem,
    PlannedSection,
    ProjectScale,
    ProposalPayload,
    ResourceKind,
    StepReporter,
    StudyItem,
    SynthesizedLearningPath,
    SynthesizedSection,
)


def _sample_briefing_dict() -> dict[str, object]:
    return {
        "topic": "FastAPI e SQLAlchemy Async",
        "practical_goal": "Construir uma API assíncrona com autenticação e fila de jobs",
        "prior_knowledge": "Python intermediário e SQL básico",
        "stack_context": "Python 3.12, PostgreSQL, Redis, Docker",
        "project_scale": "MEDIUM",
        "additional_notes": "   ",
    }


def _sample_proposal_dict() -> dict[str, object]:
    return {
        "project_summary": "API REST de catálogo com fila assíncrona e autenticação por sessão.",
        "sections": [
            {
                "order_index": 1,
                "title": "Fundação Assíncrona e Persistência",
                "summary": "Configuração de SQLAlchemy 2.0 Async e migrações Alembic.",
                "planned_items": [
                    {
                        "order_index": 1,
                        "item_type": "STUDY",
                        "title": "Pool de conexões com AsyncEngine",
                        "objective": "Entender o ciclo de vida de AsyncEngine e AsyncSession.",
                    },
                    {
                        "order_index": 2,
                        "item_type": "ACTIVITY",
                        "title": "Criar tabela e migração inicial",
                        "objective": "Praticar Alembic autogenerate em banco local.",
                    },
                    {
                        "order_index": 3,
                        "item_type": "MILESTONE",
                        "title": "Entrega do repositório async testado",
                        "objective": "Validar persistência transacional com rollback em testes.",
                    },
                ],
            }
        ],
        "mapped_sources": [
            {
                "title": "SQLAlchemy 2.0 Async Documentation",
                "source_kind": "INGESTED_SOURCE",
                "url": "https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html",
                "rationale": "Referência oficial para configuração de AsyncEngine e AsyncSession.",
            },
            {
                "title": "Curso FastAPI na Prática (Udemy)",
                "source_kind": "CURATED_REFERENCE",
                "url": "https://www.udemy.com/course/fastapi-exemplo/",
                "rationale": "Exemplos práticos guiados de rotas e dependências.",
            },
        ],
        "explicit_exclusions": [
            {
                "topic": "Kubernetes e Helm Charts",
                "reason": "Fora do escopo local de desenvolvimento solicitado no briefing.",
            }
        ],
    }


def _sample_synthesized_path_dict() -> dict[str, object]:
    return {
        "title": "FastAPI & SQLAlchemy Async na Prática",
        "project_specification": "Implementar serviço backend com persistência assíncrona e testes isolados.",
        "sections": [
            {
                "order_index": 1,
                "title": "Fundação Assíncrona",
                "summary": "Base de dados async e testes com savepoints.",
                "items": [
                    {
                        "order_index": 1,
                        "item_type": "STUDY",
                        "title": "AsyncEngine e AsyncSession",
                        "conceptual_bridge": (
                            "No seu projeto, o AsyncEngine atua como o pool central de conexões "
                            "criado no lifespan, evitando abrir conexões por request."
                        ),
                        "resources": [
                            {
                                "source_kind": "INGESTED_SOURCE",
                                "title": "SQLAlchemy AsyncIO Docs",
                                "url": "https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html",
                                "relevance_note": "Seção de criação do engine e expire_on_commit=False.",
                            },
                            {
                                "source_kind": "CURATED_REFERENCE",
                                "title": "FastAPI Avançado",
                                "provider": "Udemy",
                                "recommended_scope": "Seção 4: Aulas 18 a 21 (Somente setup async)",
                                "relevance_note": "Pula a introdução síncrona que você já domina.",
                                "url": "https://www.udemy.com/course/fastapi-exemplo/",
                            },
                        ],
                    },
                    {
                        "order_index": 2,
                        "item_type": "ACTIVITY",
                        "title": "Exercício de migração Alembic",
                        "instructions": "Crie um modelo simples e gere a revisão inicial via Alembic.",
                        "verification_criteria": [
                            "Migração aplica e reverte sem erro (upgrade/downgrade).",
                            "Constraints possuem nomes determinísticos.",
                        ],
                    },
                    {
                        "order_index": 3,
                        "item_type": "MILESTONE",
                        "title": "Repositório com isolamento transacional",
                        "deliverable_description": "Entregar camada de repositório com testes pytest usando rollback.",
                        "acceptance_criteria": [
                            "Suíte pytest roda contra PostgreSQL local sem sujar dados.",
                            "Duplicidade de chave única lança erro de domínio.",
                        ],
                    },
                ],
            }
        ],
    }


def test_briefing_input_validates_and_normalizes_whitespace() -> None:
    briefing = BriefingInput.model_validate(_sample_briefing_dict())

    assert briefing.topic == "FastAPI e SQLAlchemy Async"
    assert briefing.project_scale is ProjectScale.MEDIUM
    assert briefing.additional_notes is None


def test_briefing_input_rejects_blank_required_fields_and_extra_keys() -> None:
    with pytest.raises(ValidationError):
        BriefingInput.model_validate({**_sample_briefing_dict(), "topic": "   "})

    with pytest.raises(ValidationError):
        BriefingInput.model_validate({**_sample_briefing_dict(), "unexpected": "nope"})


def test_proposal_payload_and_feedback_revision_validate_strictly() -> None:
    proposal = ProposalPayload.model_validate(_sample_proposal_dict())

    assert len(proposal.sections) == 1
    assert proposal.sections[0].planned_items[0].item_type is ItemType.STUDY
    assert proposal.mapped_sources[0].source_kind is ResourceKind.INGESTED_SOURCE
    assert proposal.explicit_exclusions[0].topic == "Kubernetes e Helm Charts"

    feedback_in = FeedbackInput(
        previous_proposal=proposal,
        user_feedback="Adicione configuração de Docker Compose para o ambiente local.",
        previous_version_number=1,
    )
    revision_out = FeedbackRevisionOutput(
        route_taken=FeedbackRoute.TARGETED,
        route_rationale="Ajuste pontual de infraestrutura sem mudar o foco principal.",
        proposal=proposal,
    )

    assert feedback_in.previous_version_number == 1
    assert revision_out.route_taken is FeedbackRoute.TARGETED


def test_proposal_rejects_non_sequential_order_index() -> None:
    payload = _sample_proposal_dict()
    sections = payload["sections"]
    assert isinstance(sections, list)
    sections[0]["planned_items"][1]["order_index"] = 3

    with pytest.raises(ValidationError, match="sequential order_index"):
        ProposalPayload.model_validate(payload)


def test_synthesized_learning_path_discriminates_items_and_resources() -> None:
    path = SynthesizedLearningPath.model_validate(_sample_synthesized_path_dict())

    items = path.sections[0].items
    assert isinstance(items[0], StudyItem)
    assert isinstance(items[1], ActivityItem)
    assert isinstance(items[2], MilestoneItem)

    assert isinstance(items[0].resources[0], IngestedSourceResource)
    assert isinstance(items[0].resources[1], CuratedReferenceResource)
    assert items[0].resources[1].recommended_scope.startswith("Seção 4")


def test_discriminated_unions_reject_mismatched_fields_and_missing_requireds() -> None:
    # STUDY item missing conceptual_bridge
    bad_study = _sample_synthesized_path_dict()
    del bad_study["sections"][0]["items"][0]["conceptual_bridge"]  # type: ignore[index]
    with pytest.raises(ValidationError):
        SynthesizedLearningPath.model_validate(bad_study)

    # MILESTONE item carrying STUDY-only field conceptual_bridge (extra="forbid")
    leaky_milestone = _sample_synthesized_path_dict()
    leaky_milestone["sections"][0]["items"][2]["conceptual_bridge"] = "campo errado"  # type: ignore[index]
    with pytest.raises(ValidationError):
        SynthesizedLearningPath.model_validate(leaky_milestone)

    # CURATED_REFERENCE missing surgical recommended_scope
    bad_curated = _sample_synthesized_path_dict()
    del bad_curated["sections"][0]["items"][0]["resources"][1]["recommended_scope"]  # type: ignore[index]
    with pytest.raises(ValidationError):
        SynthesizedLearningPath.model_validate(bad_curated)

    # INGESTED_SOURCE with non-HTTP URL scheme
    bad_url = _sample_synthesized_path_dict()
    bad_url["sections"][0]["items"][0]["resources"][0]["url"] = "javascript:alert(1)"  # type: ignore[index]
    with pytest.raises(ValidationError, match="http:// or https://"):
        SynthesizedLearningPath.model_validate(bad_url)


def test_contract_models_are_immutable() -> None:
    briefing = BriefingInput.model_validate(_sample_briefing_dict())
    with pytest.raises(ValidationError):
        briefing.topic = "Outro tema"  # type: ignore[misc]

    path = SynthesizedLearningPath.model_validate(_sample_synthesized_path_dict())
    assert isinstance(path.sections, tuple)
    assert isinstance(path.sections[0].items, tuple)


@pytest.mark.asyncio
async def test_learning_engine_port_structural_typing_and_step_reporter() -> None:
    class InMemoryStubEngine:
        async def generate_initial_proposal(
            self,
            briefing: BriefingInput,
            *,
            on_step: StepReporter | None = None,
        ) -> ProposalPayload:
            if on_step is not None:
                await on_step("Gerando proposta inicial")
            return ProposalPayload.model_validate(_sample_proposal_dict())

        async def revise_proposal_with_feedback(
            self,
            briefing: BriefingInput,
            feedback: FeedbackInput,
            *,
            on_step: StepReporter | None = None,
        ) -> FeedbackRevisionOutput:
            if on_step is not None:
                await on_step("Revisando proposta")
            return FeedbackRevisionOutput(
                route_taken=FeedbackRoute.LOCAL,
                route_rationale="Ajuste textual local.",
                proposal=feedback.previous_proposal,
            )

        async def synthesize_learning_path(
            self,
            briefing: BriefingInput,
            approved_proposal: ProposalPayload,
            *,
            on_step: StepReporter | None = None,
        ) -> SynthesizedLearningPath:
            if on_step is not None:
                await on_step("Sintetizando trilha")
            return SynthesizedLearningPath.model_validate(_sample_synthesized_path_dict())

    engine = InMemoryStubEngine()
    assert isinstance(engine, LearningEnginePort)

    reported_steps: list[str] = []

    async def capture_step(step: str) -> None:
        reported_steps.append(step)

    briefing = BriefingInput.model_validate(_sample_briefing_dict())
    proposal = await engine.generate_initial_proposal(briefing, on_step=capture_step)
    revision = await engine.revise_proposal_with_feedback(
        briefing,
        FeedbackInput(
            previous_proposal=proposal,
            user_feedback="Simplifique os títulos.",
            previous_version_number=1,
        ),
        on_step=capture_step,
    )
    synthesized = await engine.synthesize_learning_path(
        briefing, revision.proposal, on_step=capture_step
    )

    assert reported_steps == [
        "Gerando proposta inicial",
        "Revisando proposta",
        "Sintetizando trilha",
    ]
    assert isinstance(synthesized, SynthesizedLearningPath)
    assert isinstance(
        ExplicitExclusion(topic="A", reason="B"),
        ExplicitExclusion,
    )
    assert isinstance(
        MappedSource(title="Docs", source_kind=ResourceKind.INGESTED_SOURCE, rationale="Oficial"),
        MappedSource,
    )
    assert isinstance(
        PlannedSection(
            order_index=1,
            title="S1",
            summary="Resumo",
            planned_items=(
                PlannedItem(
                    order_index=1,
                    item_type=ItemType.STUDY,
                    title="T1",
                    objective="Obj",
                ),
            ),
        ),
        PlannedSection,
    )
    assert isinstance(
        SynthesizedSection(
            order_index=1,
            title="S1",
            summary="Resumo",
            items=(
                MilestoneItem(
                    order_index=1,
                    title="M1",
                    deliverable_description="Entrega",
                    acceptance_criteria=("Critério 1",),
                ),
            ),
        ),
        SynthesizedSection,
    )
