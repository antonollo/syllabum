"""Deterministic Phase 1 adapter implementing `LearningEnginePort` without real LLMs."""

from __future__ import annotations

import asyncio
import re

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
    SynthesizedSectionItem,
)

_DEEP_RESEARCH_KEYWORDS: tuple[str, ...] = (
    "mudar",
    "trocar",
    "outro foco",
    "outra stack",
    "rejeit",
    "refazer",
    "substituir fontes",
    "deep",
    "pesquisa profunda",
    "pivot",
)

_TARGETED_KEYWORDS: tuple[str, ...] = (
    "incluir",
    "adicionar",
    "acrescentar",
    "builder",
    "vite",
    "docker",
    "configura",
    "curso",
    "doc",
    "recurso",
    "ferramenta",
    "targeted",
    "busca pontual",
)


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return cleaned or "syllabum-topic"


class FakeLearningEngineAdapter:
    """Deterministic LearningEnginePort adapter for Phase 1 product engineering & tests.

    Produces strict `contracts/` payloads reflecting the briefing's topic, goal, stack,
    and scale, supports all three feedback routes (`LOCAL`, `TARGETED`, `DEEP_RESEARCH`),
    and synthesizes frozen Contextual Bridge learning paths matching approved proposals.
    """

    def __init__(self, *, step_delay_seconds: float = 0.0) -> None:
        if step_delay_seconds < 0:
            raise ValueError("step_delay_seconds must be >= 0.")
        self._step_delay_seconds = step_delay_seconds

    async def _emit_step(
        self, on_step: StepReporter | None, message: str
    ) -> None:
        if on_step is not None:
            await on_step(message)
        if self._step_delay_seconds > 0:
            await asyncio.sleep(self._step_delay_seconds)

    @staticmethod
    def classify_feedback_route(user_feedback: str) -> tuple[FeedbackRoute, str]:
        """Deterministically classify user feedback into LOCAL, TARGETED, or DEEP_RESEARCH."""
        normalized = user_feedback.lower()
        for keyword in _DEEP_RESEARCH_KEYWORDS:
            if keyword in normalized:
                return (
                    FeedbackRoute.DEEP_RESEARCH,
                    f"Feedback indica mudança estrutural de escopo ou fontes (sinal: '{keyword}'); executando nova pesquisa profunda.",
                )
        for keyword in _TARGETED_KEYWORDS:
            if keyword in normalized:
                return (
                    FeedbackRoute.TARGETED,
                    f"Feedback pede ajuste pontual de ferramenta ou recurso (sinal: '{keyword}'); executando busca pontual sem descartar a base.",
                )
        return (
            FeedbackRoute.LOCAL,
            "Feedback de refinamento local de escopo e redação; ajustando ementa sem nova pesquisa externa.",
        )

    async def generate_initial_proposal(
        self,
        briefing: BriefingInput,
        *,
        on_step: StepReporter | None = None,
    ) -> ProposalPayload:
        """Generate a deterministic initial syllabus proposal (`v1`) for the briefing."""
        await self._emit_step(on_step, "Analisando briefing e objetivo prático")
        slug = _slugify(briefing.topic)

        await self._emit_step(on_step, "Mapeando fontes abertas e referências curadas")
        mapped_sources = (
            MappedSource(
                title=f"Documentação Oficial — {briefing.topic}",
                source_kind=ResourceKind.INGESTED_SOURCE,
                url=f"https://docs.syllabum.example/{slug}/overview",
                rationale=f"Base técnica primária alinhada à stack ({briefing.stack_context}).",
            ),
            MappedSource(
                title=f"Guia de Arquitetura Prática — {briefing.topic}",
                source_kind=ResourceKind.INGESTED_SOURCE,
                url=f"https://docs.syllabum.example/{slug}/architecture",
                rationale="Padrões recomendados para o caso de uso descrito no briefing.",
            ),
            MappedSource(
                title=f"Curso Prático de {briefing.topic} (Recorte Curado)",
                source_kind=ResourceKind.CURATED_REFERENCE,
                url=f"https://courses.syllabum.example/{slug}",
                rationale="Aulas específicas selecionadas sem repetir fundamentos que você já conhece.",
            ),
        )

        await self._emit_step(on_step, "Estruturando ementa e exclusões explícitas")
        sections = self._build_initial_sections(briefing)
        exclusions = (
            ExplicitExclusion(
                topic=f"Introdução básica redundante sobre {briefing.prior_knowledge}",
                reason="Você já domina essa base segundo o conhecimento prévio informado.",
            ),
            ExplicitExclusion(
                topic="Orquestração distribuída em cluster (Kubernetes / multi-região)",
                reason=f"Fora da escala {briefing.project_scale.value} e do foco prático imediato.",
            ),
        )

        return ProposalPayload(
            project_summary=(
                f"Projeto prático ({briefing.project_scale.value}) em {briefing.topic} "
                f"voltado a: {briefing.practical_goal}. Stack alvo: {briefing.stack_context}."
            ),
            sections=sections,
            mapped_sources=mapped_sources,
            explicit_exclusions=exclusions,
        )

    async def revise_proposal_with_feedback(
        self,
        briefing: BriefingInput,
        feedback: FeedbackInput,
        *,
        on_step: StepReporter | None = None,
    ) -> FeedbackRevisionOutput:
        """Route feedback through LOCAL, TARGETED, or DEEP_RESEARCH and return `vN+1`."""
        await self._emit_step(on_step, "Analisando feedback sobre a proposta atual")
        route, rationale = self.classify_feedback_route(feedback.user_feedback)
        next_version = feedback.previous_version_number + 1

        if route is FeedbackRoute.LOCAL:
            await self._emit_step(
                on_step, f"Aplicando refinamento LOCAL para versão v{next_version}"
            )
            revised = self._apply_local_revision(feedback)
        elif route is FeedbackRoute.TARGETED:
            await self._emit_step(
                on_step, f"Executando busca TARGETED para versão v{next_version}"
            )
            revised = self._apply_targeted_revision(briefing, feedback)
        else:
            await self._emit_step(
                on_step, f"Executando nova DEEP_RESEARCH para versão v{next_version}"
            )
            revised = self._apply_deep_research_revision(briefing, feedback)

        await self._emit_step(
            on_step, f"Validando contrato da proposta revisada v{next_version}"
        )
        return FeedbackRevisionOutput(
            route_taken=route,
            route_rationale=rationale,
            proposal=revised,
        )

    async def synthesize_learning_path(
        self,
        briefing: BriefingInput,
        approved_proposal: ProposalPayload,
        *,
        on_step: StepReporter | None = None,
    ) -> SynthesizedLearningPath:
        """Synthesize a frozen Contextual Bridge learning path matching the approved proposal."""
        await self._emit_step(on_step, "Carregando escopo aprovado e fontes mapeadas")
        ingested_sources = [
            s
            for s in approved_proposal.mapped_sources
            if s.source_kind is ResourceKind.INGESTED_SOURCE and s.url is not None
        ]
        curated_sources = [
            s
            for s in approved_proposal.mapped_sources
            if s.source_kind is ResourceKind.CURATED_REFERENCE
        ]
        slug = _slugify(briefing.topic)

        default_ingested_url = (
            ingested_sources[0].url
            if ingested_sources and ingested_sources[0].url is not None
            else f"https://docs.syllabum.example/{slug}/reference"
        )
        default_ingested_title = (
            ingested_sources[0].title
            if ingested_sources
            else f"Documentação Oficial — {briefing.topic}"
        )
        default_curated_title = (
            curated_sources[0].title
            if curated_sources
            else f"Curso Curado — {briefing.topic}"
        )
        default_curated_url = curated_sources[0].url if curated_sources else None

        synthesized_sections: list[SynthesizedSection] = []
        total_sections = len(approved_proposal.sections)

        for section in approved_proposal.sections:
            await self._emit_step(
                on_step,
                f"Sintetizando seção {section.order_index}/{total_sections}: {section.title}",
            )
            items: list[SynthesizedSectionItem] = []
            for planned in section.planned_items:
                if planned.item_type is ItemType.STUDY:
                    source_for_item = (
                        ingested_sources[
                            (section.order_index + planned.order_index - 2)
                            % len(ingested_sources)
                        ]
                        if ingested_sources
                        else None
                    )
                    ingested_url = (
                        source_for_item.url
                        if source_for_item and source_for_item.url is not None
                        else default_ingested_url
                    )
                    ingested_title = (
                        source_for_item.title
                        if source_for_item
                        else default_ingested_title
                    )
                    items.append(
                        StudyItem(
                            order_index=planned.order_index,
                            title=planned.title,
                            conceptual_bridge=(
                                f"Ponte conceitual para '{planned.title}': {planned.objective} "
                                f"No seu projeto ({briefing.practical_goal}) com {briefing.stack_context}, "
                                f"este conceito conecta diretamente a teoria da documentação aberta à decisão "
                                f"que você aplicará na próxima atividade."
                            ),
                            resources=(
                                IngestedSourceResource(
                                    title=ingested_title,
                                    url=ingested_url,
                                    relevance_note=(
                                        f"Fonte aberta ancorando '{planned.title}' para {briefing.stack_context}."
                                    ),
                                ),
                                CuratedReferenceResource(
                                    title=default_curated_title,
                                    provider="Plataforma Curada",
                                    recommended_scope=(
                                        f"Seção {section.order_index}, Aula {planned.order_index} "
                                        f"(foco exclusivo em {planned.title})"
                                    ),
                                    relevance_note=(
                                        "Recorte cirúrgico para reforço visual sem rever conteúdo introdutório."
                                    ),
                                    url=default_curated_url,
                                ),
                            ),
                        )
                    )
                elif planned.item_type is ItemType.ACTIVITY:
                    items.append(
                        ActivityItem(
                            order_index=planned.order_index,
                            title=planned.title,
                            instructions=(
                                f"Implemente a prática '{planned.title}' usando {briefing.stack_context}. "
                                f"Objetivo: {planned.objective}"
                            ),
                            verification_criteria=(
                                f"Código compila/executa localmente em {briefing.stack_context}.",
                                f"Resultado demonstra na prática: {planned.objective}",
                            ),
                        )
                    )
                else:
                    items.append(
                        MilestoneItem(
                            order_index=planned.order_index,
                            title=planned.title,
                            deliverable_description=(
                                f"Marco da Seção {section.order_index}: {planned.title}. "
                                f"Entrega incremental conectada ao projeto '{briefing.practical_goal}'."
                            ),
                            acceptance_criteria=(
                                f"Entrega atende ao objetivo da seção: {planned.objective}",
                                "Testes ou evidência executável anexada no link do repositório/entregável.",
                            ),
                        )
                    )

            synthesized_sections.append(
                SynthesizedSection(
                    order_index=section.order_index,
                    title=section.title,
                    summary=section.summary,
                    items=tuple(items),
                )
            )

        await self._emit_step(on_step, "Finalizando snapshot imutável da trilha")
        return SynthesizedLearningPath(
            title=f"Trilha Prática: {briefing.topic}",
            project_specification=(
                f"{approved_proposal.project_summary} "
                f"Critério geral de conclusão: completar todas as {total_sections} seções em sequência."
            ),
            sections=tuple(synthesized_sections),
        )

    def _build_initial_sections(
        self, briefing: BriefingInput
    ) -> tuple[PlannedSection, ...]:
        section_templates: list[tuple[str, str, tuple[tuple[ItemType, str, str], ...]]] = [
            (
                f"Fundação e Arquitetura em {briefing.topic}",
                f"Estruturar a base do projeto usando {briefing.stack_context}.",
                (
                    (
                        ItemType.STUDY,
                        f"Modelo mental de {briefing.topic}",
                        f"Conectar fundamentos de {briefing.topic} ao objetivo '{briefing.practical_goal}'.",
                    ),
                    (
                        ItemType.ACTIVITY,
                        f"Setup inicial em {briefing.stack_context}",
                        f"Configurar o esqueleto executável do projeto na stack {briefing.stack_context}.",
                    ),
                    (
                        ItemType.MILESTONE,
                        "Base funcional validada localmente",
                        "Entregar estrutura inicial rodando com verificação automatizada mínima.",
                    ),
                ),
            ),
            (
                f"Fluxo Principal e Integração de {briefing.topic}",
                f"Implementar o núcleo funcional diretamente ligado a: {briefing.practical_goal}.",
                (
                    (
                        ItemType.STUDY,
                        f"Padrões de integração e contratos em {briefing.topic}",
                        "Dominar fronteiras entre camadas, tratamento de erros e contratos de dados.",
                    ),
                    (
                        ItemType.ACTIVITY,
                        "Implementação guiada do caso de uso principal",
                        f"Construir o fluxo central de '{briefing.practical_goal}' com validação de entrada.",
                    ),
                    (
                        ItemType.MILESTONE,
                        "Entrega do núcleo funcional ponta a ponta",
                        "Demonstrar o fluxo completo operando com casos de sucesso e erro cobertos.",
                    ),
                ),
            ),
            (
                f"Resiliência, Testes e Observabilidade em {briefing.topic}",
                "Endurecer o projeto com testes determinísticos e proteção contra falhas comuns.",
                (
                    (
                        ItemType.STUDY,
                        "Estratégias de teste e diagnóstico de falhas",
                        "Isolar estado entre execuções e diagnosticar gargalos reais.",
                    ),
                    (
                        ItemType.ACTIVITY,
                        "Suíte de testes automatizados de regressão",
                        "Cobrir cenários críticos de borda e concorrência no projeto.",
                    ),
                    (
                        ItemType.MILESTONE,
                        "Release verificado com suíte verde",
                        "Consolidar documentação operacional e evidência de testes aprovados.",
                    ),
                ),
            ),
            (
                f"Escala, Refinamento e Entrega Final de {briefing.topic}",
                "Polimento arquitetural e preparação para evolução contínua em produção.",
                (
                    (
                        ItemType.STUDY,
                        "Trade-offs de evolução e manutenção",
                        "Avaliar gargalos de desempenho, acoplamento e pontos de extensão.",
                    ),
                    (
                        ItemType.ACTIVITY,
                        "Revisão arquitetural e hardening final",
                        "Refatorar pontos críticos identificados e documentar decisões técnicas.",
                    ),
                    (
                        ItemType.MILESTONE,
                        "Entrega final do projeto prático completo",
                        f"Publicar solução final cumprindo integralmente: {briefing.practical_goal}.",
                    ),
                ),
            ),
        ]

        count_by_scale = {
            ProjectScale.SMALL: 2,
            ProjectScale.MEDIUM: 3,
            ProjectScale.LARGE: 4,
        }
        selected = section_templates[: count_by_scale[briefing.project_scale]]

        return tuple(
            PlannedSection(
                order_index=sec_idx,
                title=title,
                summary=summary,
                planned_items=tuple(
                    PlannedItem(
                        order_index=item_idx,
                        item_type=item_type,
                        title=item_title,
                        objective=item_objective,
                    )
                    for item_idx, (item_type, item_title, item_objective) in enumerate(
                        items_spec, start=1
                    )
                ),
            )
            for sec_idx, (title, summary, items_spec) in enumerate(selected, start=1)
        )

    def _apply_local_revision(self, feedback: FeedbackInput) -> ProposalPayload:
        prev = feedback.previous_proposal
        note = feedback.user_feedback
        updated_sections = tuple(
            PlannedSection(
                order_index=sec.order_index,
                title=sec.title,
                summary=(
                    f"{sec.summary} (Ajuste local: {note})"
                    if sec.order_index == 1
                    else sec.summary
                ),
                planned_items=sec.planned_items,
            )
            for sec in prev.sections
        )
        return ProposalPayload(
            project_summary=f"{prev.project_summary} Refinamento aplicado: {note}",
            sections=updated_sections,
            mapped_sources=prev.mapped_sources,
            explicit_exclusions=prev.explicit_exclusions,
        )

    def _apply_targeted_revision(
        self, briefing: BriefingInput, feedback: FeedbackInput
    ) -> ProposalPayload:
        prev = feedback.previous_proposal
        note = feedback.user_feedback
        slug = _slugify(note[:40])

        first = prev.sections[0]
        new_item = PlannedItem(
            order_index=len(first.planned_items) + 1,
            item_type=ItemType.STUDY,
            title=f"Tópico direcionado: {note[:60]}",
            objective=f"Atender ao ajuste pontual solicitado na stack ({briefing.stack_context}).",
        )
        updated_first = PlannedSection(
            order_index=first.order_index,
            title=first.title,
            summary=first.summary,
            planned_items=(*first.planned_items, new_item),
        )
        targeted_source = MappedSource(
            title=f"Referência Pontual — {note[:50]}",
            source_kind=ResourceKind.INGESTED_SOURCE,
            url=f"https://docs.syllabum.example/targeted/{slug}",
            rationale=f"Fonte adicionada via busca TARGETED para cobrir: {note}",
        )
        return ProposalPayload(
            project_summary=f"{prev.project_summary} Inclusão pontual: {note}",
            sections=(updated_first, *prev.sections[1:]),
            mapped_sources=(*prev.mapped_sources, targeted_source),
            explicit_exclusions=prev.explicit_exclusions,
        )

    def _apply_deep_research_revision(
        self, briefing: BriefingInput, feedback: FeedbackInput
    ) -> ProposalPayload:
        note = feedback.user_feedback
        slug = _slugify(f"{briefing.topic}-{note[:32]}")
        new_sources = (
            MappedSource(
                title=f"Nova Fonte Primária (Deep Research) — {note[:45]}",
                source_kind=ResourceKind.INGESTED_SOURCE,
                url=f"https://docs.syllabum.example/deep/{slug}/guide",
                rationale=f"Substitui fontes anteriores para atender ao redirecionamento: {note}",
            ),
            MappedSource(
                title=f"Curso Alternativo Curado — {briefing.topic}",
                source_kind=ResourceKind.CURATED_REFERENCE,
                url=f"https://courses.syllabum.example/deep/{slug}",
                rationale="Nova curadoria alinhada ao escopo redefinido pelo usuário.",
            ),
        )
        new_sections = (
            PlannedSection(
                order_index=1,
                title=f"Reestruturação de Base: {note[:50]}",
                summary=f"Nova fundação pesquisada do zero em função de: {note}",
                planned_items=(
                    PlannedItem(
                        order_index=1,
                        item_type=ItemType.STUDY,
                        title="Novos fundamentos e comparação arquitetural",
                        objective=f"Alinhar o projeto ao redirecionamento '{note}'.",
                    ),
                    PlannedItem(
                        order_index=2,
                        item_type=ItemType.ACTIVITY,
                        title="Protótipo validando o novo direcionamento",
                        objective=f"Testar rapidamente a nova abordagem em {briefing.stack_context}.",
                    ),
                    PlannedItem(
                        order_index=3,
                        item_type=ItemType.MILESTONE,
                        title="Base reestruturada validada",
                        objective="Confirmar funcionamento do novo núcleo técnico escolhido.",
                    ),
                ),
            ),
            PlannedSection(
                order_index=2,
                title=f"Implementação Integrada ({briefing.topic})",
                summary=f"Consolidar a entrega final alinhada a '{briefing.practical_goal}' e '{note}'.",
                planned_items=(
                    PlannedItem(
                        order_index=1,
                        item_type=ItemType.STUDY,
                        title="Padrões de integração no novo escopo",
                        objective="Conectar as novas fontes pesquisadas à entrega final.",
                    ),
                    PlannedItem(
                        order_index=2,
                        item_type=ItemType.MILESTONE,
                        title="Entrega final do escopo revisado",
                        objective=f"Concluir projeto prático refletindo '{note}'.",
                    ),
                ),
            ),
        )
        new_exclusions = (
            ExplicitExclusion(
                topic="Abordagem e fontes rejeitadas na versão anterior",
                reason=f"Descartadas após redirecionamento explícito do usuário: {note}",
            ),
        )
        return ProposalPayload(
            project_summary=(
                f"Escopo reestruturado via DEEP_RESEARCH para {briefing.topic}: "
                f"{briefing.practical_goal} (novo foco: {note})."
            ),
            sections=new_sections,
            mapped_sources=new_sources,
            explicit_exclusions=new_exclusions,
        )
