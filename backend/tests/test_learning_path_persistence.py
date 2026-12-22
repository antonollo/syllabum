"""PostgreSQL + ARQ integration tests for `LearningPath` synthesis persistence, ordering, and constraints."""

from __future__ import annotations

import uuid

from arq import create_pool
import pytest
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ai_engine import FakeLearningEngineAdapter
from contracts import (
    ActivityItem,
    BriefingInput,
    CuratedReferenceResource,
    ExplicitExclusion,
    IngestedSourceResource,
    ItemType,
    MappedSource,
    MilestoneItem,
    PlannedItem,
    PlannedSection,
    ProjectScale,
    ProposalPayload,
    ResourceKind,
    StudyItem,
    SynthesizedLearningPath,
    SynthesizedSection,
)
from product.application.briefing_service import BriefingService
from product.config import Settings
from product.domain.briefings import ProposalStatus
from product.domain.jobs import JobStatus, JobTargetType
from product.domain.learning_paths import (
    ItemProgressStatus,
    LearningPathAlreadyExistsError,
    LearningPathStatus,
)
from product.infrastructure.db.models.learning_path import (
    ItemProgress,
    ItemResource,
    PathSection,
    SectionItem,
)
from product.infrastructure.db.models.user import User
from product.infrastructure.db.repositories.briefing_repository import BriefingRepository
from product.infrastructure.db.repositories.job_run_repository import JobRunRepository
from product.infrastructure.db.repositories.learning_path_repository import (
    LearningPathRepository,
)
from product.infrastructure.db.repositories.proposal_version_repository import (
    ProposalVersionRepository,
)
from product.infrastructure.db.repositories.user_repository import UserRepository
from product.infrastructure.db.session import create_db_engine, create_session_factory
from product.infrastructure.jobs import (
    JobDispatcher,
    RedisJobLockManager,
    build_job_lock_key,
)
from product.infrastructure.redis import close_redis_client, create_redis_client
from product.infrastructure.worker import (
    persist_initial_proposal_result,
    persist_synthesized_path_result,
    run_initial_proposal_job,
    run_synthesize_path_job,
)


async def _create_test_user(db_session: AsyncSession, suffix: str) -> uuid.UUID:
    user = await UserRepository(db_session).create(
        name=f"Learning Path User {suffix}",
        email=f"lp-test-{suffix}-{uuid.uuid4().hex[:8]}@example.com",
        password_hash="argon2id-test-hash",
    )
    return user.id


def _sample_briefing_input() -> BriefingInput:
    return BriefingInput(
        topic="SQLAlchemy 2.0 Async e PostgreSQL",
        practical_goal="Construir camada de persistência transacional com testes reais",
        prior_knowledge="Python intermediário e SQL básico",
        stack_context="Python 3.12, FastAPI, SQLAlchemy 2.0, PostgreSQL 16",
        project_scale=ProjectScale.SMALL,
        additional_notes="Foco em integridade relacional",
    )


def _sample_proposal_payload() -> ProposalPayload:
    return ProposalPayload(
        project_summary="Serviço de persistência assíncrona validado por constraints PostgreSQL.",
        sections=(
            PlannedSection(
                order_index=1,
                title="Seção 1 — Engine e Sessões",
                summary="Configuração do pool e ciclo de vida de sessões curtas.",
                planned_items=(
                    PlannedItem(
                        order_index=1,
                        item_type=ItemType.STUDY,
                        title="AsyncEngine vs AsyncSession",
                        objective="Dominar pool de conexões e expire_on_commit=False.",
                    ),
                    PlannedItem(
                        order_index=2,
                        item_type=ItemType.ACTIVITY,
                        title="Configurar fábrica de sessões",
                        objective="Subir healthcheck com SELECT 1 no PostgreSQL.",
                    ),
                    PlannedItem(
                        order_index=3,
                        item_type=ItemType.MILESTONE,
                        title="Camada de conexão verificada",
                        objective="Entregar suíte de infraestrutura passando.",
                    ),
                ),
            ),
        ),
        mapped_sources=(
            MappedSource(
                title="SQLAlchemy 2.0 Async Docs",
                source_kind=ResourceKind.INGESTED_SOURCE,
                rationale="Documentação oficial aberta.",
                url="https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html",
            ),
            MappedSource(
                title="Curso PostgreSQL na Prática",
                source_kind=ResourceKind.CURATED_REFERENCE,
                rationale="Aulas específicas sobre índices e constraints.",
                url="https://courses.syllabum.example/postgres",
            ),
        ),
        explicit_exclusions=(
            ExplicitExclusion(
                topic="Sharding multi-região",
                reason="Fora do escopo SMALL.",
            ),
        ),
    )


def _sample_synthesized_learning_path() -> SynthesizedLearningPath:
    """Constrói uma trilha Contextual Bridge com 2 seções e itens intercalados para testar ordenação."""
    return SynthesizedLearningPath(
        title="Trilha Prática: SQLAlchemy 2.0 Async e PostgreSQL",
        project_specification=(
            "Construir camada de persistência transacional com separação entre snapshot "
            "estrutural congelado e estado mutável de execução."
        ),
        sections=(
            SynthesizedSection(
                order_index=1,
                title="Seção 1 — Fundação Assíncrona",
                summary="Pool de conexões, transações e migrações determinísticas.",
                items=(
                    StudyItem(
                        order_index=1,
                        title="Pool de conexões e ciclo de vida da AsyncSession",
                        conceptual_bridge=(
                            "Conecta o funcionamento do AsyncEngine à prevenção de MissingGreenlet "
                            "no projeto de persistência."
                        ),
                        resources=(
                            IngestedSourceResource(
                                title="SQLAlchemy 2.0 AsyncIO Documentation",
                                url="https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html",
                                relevance_note="Referência primária aberta para AsyncSession.",
                            ),
                            CuratedReferenceResource(
                                title="Curso Arquitetura Python Async",
                                provider="Syllabum Academy",
                                recommended_scope="Módulo 2, Aulas 3 e 4 (apenas Session Lifecycle)",
                                relevance_note="Recorte cirúrgico sem rever sintaxe básica de async/await.",
                                url=None,
                            ),
                        ),
                    ),
                    ActivityItem(
                        order_index=2,
                        title="Implementar repositório com savepoint begin_nested",
                        instructions="Crie um repositório que traduza violação única 23505 em erro de domínio.",
                        verification_criteria=(
                            "Savepoint preserva a transação externa após conflito.",
                            "Teste automatizado valida tradução da exceção.",
                        ),
                    ),
                    MilestoneItem(
                        order_index=3,
                        title="Fundação transacional homologada",
                        deliverable_description="Módulo de sessão + migração inicial aplicada e testada.",
                        acceptance_criteria=(
                            "alembic upgrade head executa sem erros.",
                            "Todos os testes de integração passam contra PostgreSQL real.",
                        ),
                    ),
                ),
            ),
            SynthesizedSection(
                order_index=2,
                title="Seção 2 — Modelagem Polimórfica e Eager Loading",
                summary="Relacionamentos ordenados, selectinload e constraints de integridade.",
                items=(
                    StudyItem(
                        order_index=1,
                        title="Eager loading com selectinload em árvores profundas",
                        conceptual_bridge="Evita N+1 e lazy loads implícitos ao carregar seções e itens.",
                        resources=(
                            IngestedSourceResource(
                                title="Relationship Loading Techniques",
                                url="https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html",
                                relevance_note="Guia oficial de selectinload.",
                            ),
                        ),
                    ),
                    MilestoneItem(
                        order_index=2,
                        title="Entrega final da camada de persistência",
                        deliverable_description="Repositório completo com árvore ordenada e progresso 1:1.",
                        acceptance_criteria=(
                            "Round-trip do contrato SynthesizedLearningPath 100% fiel.",
                        ),
                    ),
                ),
            ),
        ),
    )


async def _create_approved_briefing_and_proposal(
    db_session: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> tuple[uuid.UUID, uuid.UUID]:
    briefing_repo = BriefingRepository(db_session)
    proposal_repo = ProposalVersionRepository(db_session)
    briefing = await briefing_repo.create(
        user_id=user_id,
        briefing_input=_sample_briefing_input(),
    )
    proposal = await proposal_repo.create_version(
        briefing_id=briefing.id,
        version_number=1,
        payload=_sample_proposal_payload(),
        status=ProposalStatus.DRAFT,
    )
    await proposal_repo.mark_approved(proposal)
    await briefing_repo.mark_approved(briefing.id)
    return briefing.id, proposal.id


@pytest.mark.asyncio
async def test_learning_path_repository_persists_ordered_tree_resources_and_separate_progress(
    db_session: AsyncSession,
) -> None:
    owner_id = await _create_test_user(db_session, "owner")
    other_id = await _create_test_user(db_session, "other")
    briefing_id, proposal_id = await _create_approved_briefing_and_proposal(
        db_session,
        user_id=owner_id,
    )

    repo = LearningPathRepository(db_session)
    synthesized = _sample_synthesized_learning_path()
    created = await repo.create_from_synthesis(
        user_id=owner_id,
        briefing_id=briefing_id,
        proposal_version_id=proposal_id,
        synthesized=synthesized,
    )

    assert created.status == LearningPathStatus.ACTIVE.value
    assert created.completed_at is None
    assert created.archived_at is None
    assert created.to_contract_learning_path() == synthesized

    # Isolamento estrito por user_id e busca por briefing_id
    fetched = await repo.get_by_id_for_user(
        learning_path_id=created.id,
        user_id=owner_id,
    )
    assert fetched is not None
    assert (
        await repo.get_by_id_for_user(
            learning_path_id=created.id,
            user_id=other_id,
        )
        is None
    )
    by_briefing = await repo.get_by_briefing_id_for_user(
        briefing_id=briefing_id,
        user_id=owner_id,
    )
    assert by_briefing is not None and by_briefing.id == created.id
    assert [p.id for p in await repo.list_for_user(user_id=owner_id)] == [created.id]
    assert await repo.list_for_user(user_id=other_id) == []

    # Verifica ordenação determinística de seções, itens e recursos + separação física de item_progress
    assert [s.order_index for s in fetched.sections] == [1, 2]
    sec1, sec2 = fetched.sections
    assert [i.order_index for i in sec1.items] == [1, 2, 3]
    assert [i.item_type for i in sec1.items] == ["STUDY", "ACTIVITY", "MILESTONE"]
    assert [i.order_index for i in sec2.items] == [1, 2]
    assert [i.item_type for i in sec2.items] == ["STUDY", "MILESTONE"]

    study_item = sec1.items[0]
    assert [r.order_index for r in study_item.resources] == [1, 2]
    assert study_item.resources[0].source_kind == "INGESTED_SOURCE"
    assert study_item.resources[0].provider is None
    assert study_item.resources[1].source_kind == "CURATED_REFERENCE"
    assert study_item.resources[1].provider == "Syllabum Academy"
    assert study_item.resources[1].recommended_scope is not None
    assert study_item.resources[1].url is None

    all_items = [*sec1.items, *sec2.items]
    assert len(all_items) == 5
    for item in all_items:
        assert item.progress is not None
        assert item.progress.status == ItemProgressStatus.TODO.value
        assert item.progress.notes is None
        assert item.progress.deliverable_url is None
        assert item.progress.completed_at is None

    # Idempotência/unicidade: tentar gravar segunda trilha para o mesmo briefing/proposta falha
    with pytest.raises(LearningPathAlreadyExistsError):
        await repo.create_from_synthesis(
            user_id=owner_id,
            briefing_id=briefing_id,
            proposal_version_id=proposal_id,
            synthesized=synthesized,
        )


@pytest.mark.asyncio
async def test_postgresql_constraints_enforce_polymorphic_items_resources_and_ordering(
    db_session: AsyncSession,
) -> None:
    user_id = await _create_test_user(db_session, "constraints")
    briefing_id, proposal_id = await _create_approved_briefing_and_proposal(
        db_session,
        user_id=user_id,
    )
    repo = LearningPathRepository(db_session)
    path = await repo.create_from_synthesis(
        user_id=user_id,
        briefing_id=briefing_id,
        proposal_version_id=proposal_id,
        synthesized=_sample_synthesized_learning_path(),
    )
    path_id = path.id
    sec1_id = path.sections[0].id
    study_item_id = path.sections[0].items[0].id
    assert path.sections[0].items[0].progress is not None
    study_progress_id = path.sections[0].items[0].progress.id

    # 1) Duplicate section order_index in the same learning_path rejected (23505)
    with pytest.raises(IntegrityError) as exc_info:
        async with db_session.begin_nested():
            db_session.add(
                PathSection(
                    learning_path_id=path_id,
                    order_index=1,
                    title="Seção duplicada",
                    summary="Conflito de order_index",
                )
            )
            await db_session.flush()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23505"

    # 2) STUDY item without conceptual_bridge rejected (23514)
    with pytest.raises(IntegrityError) as exc_info:
        async with db_session.begin_nested():
            db_session.add(
                SectionItem(
                    section_id=sec1_id,
                    order_index=99,
                    item_type="STUDY",
                    title="Study inválido sem ponte conceitual",
                    conceptual_bridge=None,
                )
            )
            await db_session.flush()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23514"

    # 3) STUDY item polluted with ACTIVITY instructions rejected (23514)
    with pytest.raises(IntegrityError) as exc_info:
        async with db_session.begin_nested():
            db_session.add(
                SectionItem(
                    section_id=sec1_id,
                    order_index=99,
                    item_type="STUDY",
                    title="Study poluído",
                    conceptual_bridge="Ponte válida",
                    instructions="Instrução indevida em STUDY",
                )
            )
            await db_session.flush()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23514"

    # 4) ACTIVITY item with empty criteria array rejected (23514)
    with pytest.raises(IntegrityError) as exc_info:
        async with db_session.begin_nested():
            db_session.add(
                SectionItem(
                    section_id=sec1_id,
                    order_index=99,
                    item_type="ACTIVITY",
                    title="Activity sem critérios",
                    instructions="Faça o exercício",
                    criteria=[],
                )
            )
            await db_session.flush()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23514"

    # 5) MILESTONE item missing deliverable_description rejected (23514)
    with pytest.raises(IntegrityError) as exc_info:
        async with db_session.begin_nested():
            db_session.add(
                SectionItem(
                    section_id=sec1_id,
                    order_index=99,
                    item_type="MILESTONE",
                    title="Milestone incompleto",
                    deliverable_description=None,
                    criteria=["Critério 1"],
                )
            )
            await db_session.flush()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23514"

    # 6) INGESTED_SOURCE without URL rejected (23514)
    with pytest.raises(IntegrityError) as exc_info:
        async with db_session.begin_nested():
            db_session.add(
                ItemResource(
                    section_item_id=study_item_id,
                    order_index=99,
                    source_kind="INGESTED_SOURCE",
                    title="Fonte aberta sem URL",
                    url=None,
                    relevance_note="Inválido",
                )
            )
            await db_session.flush()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23514"

    # 7) CURATED_REFERENCE missing recommended_scope rejected (23514)
    with pytest.raises(IntegrityError) as exc_info:
        async with db_session.begin_nested():
            db_session.add(
                ItemResource(
                    section_item_id=study_item_id,
                    order_index=99,
                    source_kind="CURATED_REFERENCE",
                    title="Curso pago sem recorte",
                    provider="Udemy",
                    recommended_scope=None,
                    relevance_note="Inválido",
                )
            )
            await db_session.flush()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23514"

    # 8) Invalid ItemProgress status rejected by CHECK constraint (23514)
    with pytest.raises(IntegrityError) as exc_info:
        async with db_session.begin_nested():
            progress_res = await db_session.get(ItemProgress, study_progress_id)
            assert progress_res is not None
            progress_res.status = "SKIPPED"
            await db_session.flush()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23514"

    # 9) Duplicate 1:1 ItemProgress row for the same SectionItem rejected by UNIQUE constraint (23505)
    with pytest.raises(IntegrityError) as exc_info:
        async with db_session.begin_nested():
            db_session.add(
                ItemProgress(
                    section_item_id=study_item_id,
                    status="DONE",
                )
            )
            await db_session.flush()
    assert getattr(exc_info.value.orig, "sqlstate", None) == "23505"


async def test_arq_synthesize_path_handler_persists_learning_path_and_sets_job_result_id() -> None:
    """Valida o fluxo real `approve_proposal -> run_synthesize_path_job -> persist_synthesized_path_result`."""
    settings = Settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)
    redis = create_redis_client(settings.redis_url)
    arq_pool = await create_pool(settings.arq_redis_settings)
    lock_manager = RedisJobLockManager(redis, default_ttl_seconds=120)

    created_user_id: uuid.UUID | None = None
    briefing_id: uuid.UUID | None = None
    job_ids: list[uuid.UUID] = []

    try:
        async with session_factory() as session:
            user = await UserRepository(session).create(
                name="Synthesis Worker User",
                email=f"synth-worker-{uuid.uuid4().hex[:8]}@example.com",
                password_hash="argon2id-placeholder",
            )
            await session.commit()
            created_user_id = user.id

        # 1) Cria briefing e executa geração da proposta inicial v1
        async with session_factory() as session:
            service = BriefingService(
                session=session,
                dispatcher=JobDispatcher(
                    session=session,
                    lock_manager=lock_manager,
                    arq_pool=arq_pool,
                ),
            )
            briefing, init_job = await service.create_briefing(
                user_id=created_user_id,
                briefing_input=_sample_briefing_input(),
            )
            briefing_id = briefing.id
            job_ids.append(init_job.id)

        worker_ctx = {
            "session_factory": session_factory,
            "lock_manager": lock_manager,
            "learning_engine": FakeLearningEngineAdapter(step_delay_seconds=0.0),
            "on_initial_proposal_result": persist_initial_proposal_result,
            "on_synthesize_path_result": persist_synthesized_path_result,
        }

        queued_jobs = await arq_pool.queued_jobs()
        init_queued = next(j for j in queued_jobs if j.job_id == str(init_job.id))
        await run_initial_proposal_job(worker_ctx, *init_queued.args)

        # 2) Aprova v1 (disparando SYNTHESIZE_PATH na fila ARQ) e executa o worker de síntese
        async with session_factory() as session:
            service = BriefingService(
                session=session,
                dispatcher=JobDispatcher(
                    session=session,
                    lock_manager=lock_manager,
                    arq_pool=arq_pool,
                ),
            )
            _, approved_proposal, synth_job = await service.approve_proposal(
                user_id=created_user_id,
                briefing_id=briefing_id,
                version_number=1,
            )
            approved_proposal_id = approved_proposal.id
            job_ids.append(synth_job.id)

        queued_jobs = await arq_pool.queued_jobs()
        synth_queued = next(j for j in queued_jobs if j.job_id == str(synth_job.id))
        assert synth_queued.function == "run_synthesize_path_job"
        await run_synthesize_path_job(worker_ctx, *synth_queued.args)

        # 3) Verifica JobRun SUCCEEDED com result_id == learning_path.id e árvore completa persistida
        async with session_factory() as session:
            finished_job = await JobRunRepository(session).get_by_id(synth_job.id)
            assert finished_job is not None
            assert finished_job.status == JobStatus.SUCCEEDED.value
            assert finished_job.result_id is not None

            persisted_path = await LearningPathRepository(session).get_by_id_for_user(
                learning_path_id=finished_job.result_id,
                user_id=created_user_id,
            )
            assert persisted_path is not None
            assert persisted_path.briefing_id == briefing_id
            assert persisted_path.proposal_version_id == approved_proposal_id
            assert persisted_path.status == LearningPathStatus.ACTIVE.value
            assert [s.order_index for s in persisted_path.sections] == [1, 2]

            for sec in persisted_path.sections:
                assert [i.order_index for i in sec.items] == [1, 2, 3]
                assert [i.item_type for i in sec.items] == [
                    "STUDY",
                    "ACTIVITY",
                    "MILESTONE",
                ]
                for item in sec.items:
                    assert item.progress is not None
                    assert item.progress.status == ItemProgressStatus.TODO.value
                    if item.item_type == "STUDY":
                        kinds = {r.source_kind for r in item.resources}
                        assert kinds == {"INGESTED_SOURCE", "CURATED_REFERENCE"}
    finally:
        for jid in job_ids:
            await arq_pool.zrem("arq:queue", str(jid))
            await arq_pool.delete(f"arq:job:{jid}", f"arq:result:{jid}")
        if briefing_id is not None:
            await redis.delete(build_job_lock_key(JobTargetType.BRIEFING, briefing_id))
        if created_user_id is not None:
            async with session_factory() as session:
                await session.execute(delete(User).where(User.id == created_user_id))
                await session.commit()
        await arq_pool.aclose()
        await close_redis_client(redis)
        await engine.dispose()
