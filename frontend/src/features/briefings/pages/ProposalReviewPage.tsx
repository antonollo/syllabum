import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Check,
  Code2,
  ExternalLink,
  Flag,
  GitFork,
  History,
  Loader2,
  Lock,
  Pencil,
  ShieldOff,
  Sparkles,
} from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { AdjustProposalModal } from "@/features/briefings/components/AdjustProposalModal";
import { ForkBriefingModal } from "@/features/briefings/components/ForkBriefingModal";
import {
  useApproveProposalMutation,
  useBriefing,
  useBriefingProposals,
  useForkBriefingMutation,
  useSubmitFeedbackMutation,
} from "@/features/briefings/hooks/useBriefings";
import { getActiveJobForBriefing } from "@/features/jobs/lib/active-jobs-store";
import {
  learningPathQueryKeys,
  listLearningPaths,
} from "@/features/learning-paths/api/learning-paths-api";
import { ApiError } from "@/lib/api-client";
import type {
  FeedbackRoute,
  ForkBriefingRequest,
  ItemType,
  ProjectScale,
  ProposalStatus,
} from "@/lib/types";
import { cn } from "@/lib/utils";

const SCALE_LABELS: Record<ProjectScale, string> = {
  SMALL: "Focado / Curto",
  MEDIUM: "Aplicação MVP",
  LARGE: "Aprofundado / Produção",
};

const ROUTE_BADGE: Record<FeedbackRoute, { label: string; className: string }> =
  {
    LOCAL: {
      label: "LOCAL",
      className: "border-sky-500/40 bg-sky-500/15 text-sky-300",
    },
    TARGETED: {
      label: "TARGETED",
      className: "border-amber-500/40 bg-amber-500/15 text-amber-300",
    },
    DEEP_RESEARCH: {
      label: "DEEP RESEARCH",
      className: "border-fuchsia-500/40 bg-fuchsia-500/15 text-fuchsia-300",
    },
  };

const STATUS_LABEL: Record<
  ProposalStatus,
  { text: string; variant: "new" | "progress" | "completed" | "archived" }
> = {
  DRAFT: { text: "Aguardando Aprovação", variant: "progress" },
  APPROVED: { text: "Aprovada e Congelada", variant: "completed" },
  REJECTED: { text: "Substituída", variant: "archived" },
};

function ItemTypeBadge({ type }: { type: ItemType }) {
  if (type === "STUDY") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-[#8B7CFF]/40 bg-[#5240E2]/15 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[#D8D4FE]">
        <BookOpen className="h-3 w-3" />
        Estudo
      </span>
    );
  }
  if (type === "ACTIVITY") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/40 bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-300">
        <Code2 className="h-3 w-3" />
        Atividade
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 bg-amber-500/15 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-300">
      <Flag className="h-3 w-3" />
      Milestone
    </span>
  );
}

export function ProposalReviewPage() {
  const { briefingId } = useParams<{ briefingId: string }>();
  const navigate = useNavigate();

  const {
    data: briefing,
    isPending: isLoadingBriefing,
    error: briefingError,
  } = useBriefing(briefingId);
  const {
    data: proposals = [],
    isPending: isLoadingProposals,
    error: proposalsError,
  } = useBriefingProposals(briefingId);

  const { data: relatedPaths = [] } = useQuery({
    queryKey: learningPathQueryKeys.list(briefingId),
    queryFn: () => listLearningPaths(briefingId),
    enabled: Boolean(briefingId) && briefing?.status === "APPROVED",
  });

  const feedbackMutation = useSubmitFeedbackMutation(briefingId ?? "");
  const approveMutation = useApproveProposalMutation(briefingId ?? "");
  const forkMutation = useForkBriefingMutation(briefingId ?? "");

  const [selectedVersionNumber, setSelectedVersionNumber] = useState<
    number | null
  >(null);
  const [openSections, setOpenSections] = useState<string[]>(["section-1"]);
  const [isAdjustOpen, setIsAdjustOpen] = useState(false);
  const [isForkOpen, setIsForkOpen] = useState(false);

  const sortedProposals = useMemo(
    () => [...proposals].sort((a, b) => a.version_number - b.version_number),
    [proposals],
  );

  const latestProposal = sortedProposals[sortedProposals.length - 1];
  const activeProposal =
    sortedProposals.find((p) => p.version_number === selectedVersionNumber) ??
    latestProposal;

  const activeJob = briefingId ? getActiveJobForBriefing(briefingId) : null;
  const synthesizedPath = relatedPaths[0];

  if (isLoadingBriefing || isLoadingProposals) {
    return (
      <div className="flex min-h-[50vh] flex-col items-center justify-center gap-3 text-[#938DB2]">
        <Loader2 className="h-6 w-6 animate-spin text-[#8B7CFF]" />
        <p className="text-xs">Carregando proposta de escopo...</p>
      </div>
    );
  }

  if (briefingError || proposalsError || !briefing) {
    const err = briefingError ?? proposalsError;
    return (
      <Card className="mx-auto max-w-2xl border-red-500/40">
        <CardContent className="flex items-start gap-3 p-6 text-sm text-red-200">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-400" />
          <div className="space-y-3">
            <p className="font-semibold">Não foi possível carregar o briefing</p>
            <p className="text-xs text-red-200/80">
              {err instanceof ApiError
                ? err.message
                : "Briefing não encontrado ou inacessível."}
            </p>
            <Button asChild size="sm" variant="secondary">
              <Link to="/planning">Voltar para Em Planejamento</Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (!activeProposal) {
    return (
      <Card className="mx-auto max-w-2xl">
        <CardContent className="space-y-4 p-6">
          <div className="flex items-center gap-2 text-[#D8D4FE]">
            <Sparkles className="h-5 w-5 text-[#8B7CFF]" />
            <h2 className="font-display text-2xl">
              Nenhuma proposta pronta ainda
            </h2>
          </div>
          <p className="text-sm text-[#938DB2]">
            O briefing <strong className="text-[#F4F3FA]">{briefing.topic}</strong>{" "}
            ainda está aguardando a conclusão da geração da Proposta v1.
          </p>
          <div className="flex flex-wrap gap-2">
            {activeJob && (
              <Button asChild size="sm">
                <Link
                  to={`/jobs/${activeJob.jobId}?briefingId=${encodeURIComponent(briefing.id)}`}
                >
                  Acompanhar processamento
                </Link>
              </Button>
            )}
            <Button asChild size="sm" variant="outline">
              <Link to="/planning">Voltar para Em Planejamento</Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  const allSectionKeys = activeProposal.sections.map(
    (s) => `section-${s.order_index}`,
  );
  const areAllExpanded = openSections.length === allSectionKeys.length;

  const toggleExpandAll = () => {
    setOpenSections(areAllExpanded ? [] : allSectionKeys);
  };

  const canModifyProposal =
    briefing.status === "PLANNING" && activeProposal.status === "DRAFT";

  const handleSubmitFeedback = async (userFeedback: string) => {
    const response = await feedbackMutation.mutateAsync({
      versionNumber: activeProposal.version_number,
      userFeedback,
    });
    setIsAdjustOpen(false);
    navigate(
      `/jobs/${response.job.id}?briefingId=${encodeURIComponent(briefing.id)}`,
    );
  };

  const handleApprove = async () => {
    try {
      const response = await approveMutation.mutateAsync(
        activeProposal.version_number,
      );
      navigate(
        `/jobs/${response.job.id}?briefingId=${encodeURIComponent(briefing.id)}`,
      );
    } catch {
      // Erro exibido no banner abaixo
    }
  };

  const handleFork = async (overrides: ForkBriefingRequest) => {
    const response = await forkMutation.mutateAsync(overrides);
    setIsForkOpen(false);
    navigate(
      `/jobs/${response.job.id}?briefingId=${encodeURIComponent(response.briefing.id)}`,
    );
  };

  const totalItems = activeProposal.sections.reduce(
    (acc, sec) => acc + sec.planned_items.length,
    0,
  );
  const stackChips = briefing.stack_context
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);

  const statusMeta = STATUS_LABEL[activeProposal.status];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Breadcrumb + Status pill */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 text-xs text-[#8D87AB]">
          <Link to="/paths" className="hover:text-[#D8D4FE]">
            Minhas Trilhas
          </Link>
          <span>/</span>
          <Link to="/planning" className="hover:text-[#D8D4FE]">
            Em Planejamento
          </Link>
          <span>/</span>
          <span className="text-[#D8D4FE]">
            Proposta v{activeProposal.version_number}: {briefing.topic}
          </span>
        </div>

        <Badge variant={statusMeta.variant} className="rounded-full px-3 py-1">
          Proposta v{activeProposal.version_number} · {statusMeta.text}
        </Badge>
      </div>

      {/* Cabeçalho + Ações (10-ScopeAnalysisAndValidation) */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl tracking-tight text-[#F4F3FA] sm:text-4xl">
            Análise e Validação do Escopo
          </h1>
          <p className="mt-1.5 text-sm text-[#938DB2]">
            Revise a ementa, projeto prático e exclusões antes de aprovar e
            congelar a trilha
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            type="button"
            variant="outline"
            onClick={() => setIsForkOpen(true)}
          >
            <GitFork className="h-4 w-4" />
            <span>Derivar (Fork)</span>
          </Button>

          {canModifyProposal && (
            <>
              <Button
                type="button"
                variant="secondary"
                onClick={() => setIsAdjustOpen(true)}
              >
                <Pencil className="h-4 w-4" />
                <span>Ajustar Trilha</span>
              </Button>
              <Button
                type="button"
                onClick={handleApprove}
                disabled={approveMutation.isPending}
              >
                {approveMutation.isPending ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>Aprovando...</span>
                  </>
                ) : (
                  <>
                    <Check className="h-4 w-4" />
                    <span>Aprovar e Gerar Trilha</span>
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </Button>
            </>
          )}

          {briefing.status === "APPROVED" && synthesizedPath && (
            <Button asChild>
              <Link to={`/paths/${synthesizedPath.id}`}>
                <span>Abrir Trilha Sintetizada</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
          )}
        </div>
      </div>

      {/* Erro de aprovação */}
      {approveMutation.error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-red-500/40 bg-red-500/12 px-4 py-3 text-xs text-red-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
          <span>
            {approveMutation.error instanceof ApiError
              ? approveMutation.error.message
              : "Não foi possível aprovar esta proposta."}
          </span>
        </div>
      )}

      {/* Banner de planejamento congelado após APPROVED */}
      {briefing.status === "APPROVED" && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#5240E2]/45 bg-[#5240E2]/12 px-4 py-3 text-xs text-[#D8D4FE]">
          <div className="flex items-center gap-2.5">
            <Lock className="h-4 w-4 shrink-0 text-[#8B7CFF]" />
            <span>
              <strong>Planejamento congelado:</strong> esta proposta foi aprovada
              e não aceita mais alterações. Para mudar o escopo, crie um{" "}
              <strong>Fork</strong> independente.
            </span>
          </div>
          {!synthesizedPath && activeJob && (
            <Button asChild size="sm" variant="secondary">
              <Link
                to={`/jobs/${activeJob.jobId}?briefingId=${encodeURIComponent(briefing.id)}`}
              >
                Acompanhar síntese
              </Link>
            </Button>
          )}
        </div>
      )}

      {/* Histórico de Versões (v1..vN) */}
      <Card className="border-[#6A6292]/30 bg-[#12111C]">
        <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#D8D4FE]">
              <History className="h-4 w-4 text-[#8B7CFF]" />
              Histórico de Versões:
            </span>
            {sortedProposals.map((proposal) => {
              const isSelected =
                proposal.version_number === activeProposal.version_number;
              const routeMeta = proposal.route_taken
                ? ROUTE_BADGE[proposal.route_taken]
                : null;
              return (
                <button
                  key={proposal.id}
                  type="button"
                  onClick={() =>
                    setSelectedVersionNumber(proposal.version_number)
                  }
                  className={cn(
                    "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-all cursor-pointer",
                    isSelected
                      ? "border-[#8B7CFF] bg-[#5240E2]/25 text-white"
                      : "border-[#6A6292]/30 bg-[#171625] text-[#9D97BC] hover:border-[#6A6292]/60 hover:text-[#F4F3FA]",
                  )}
                >
                  <span>v{proposal.version_number}</span>
                  <span className="text-[10px] opacity-80">
                    ({proposal.status})
                  </span>
                  {routeMeta && (
                    <span
                      className={cn(
                        "rounded border px-1.5 py-0.5 text-[9px] font-semibold",
                        routeMeta.className,
                      )}
                    >
                      {routeMeta.label}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {activeProposal.route_rationale && (
            <p className="w-full border-t border-[#6A6292]/20 pt-2.5 text-xs text-[#A39DC0]">
              <strong className="text-[#D8D4FE]">
                Roteamento ({activeProposal.route_taken}):{" "}
              </strong>
              {activeProposal.route_rationale}
            </p>
          )}

          {activeProposal.rejection_feedback && (
            <p className="w-full border-t border-[#6A6292]/20 pt-2.5 text-xs text-amber-200/90">
              <strong className="text-amber-300">
                Feedback que gerou a próxima versão:{" "}
              </strong>
              {activeProposal.rejection_feedback}
            </p>
          )}
        </CardContent>
      </Card>

      {/* Grid Principal: 8 cols esquerda + 4 cols direita */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Coluna Esquerda: Projeto Fio-Condutor + Ementa Accordion */}
        <div className="space-y-5 lg:col-span-8">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-base text-[#F4F3FA]">
                Projeto Prático Fio-Condutor (Âncora Prática)
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-sm leading-relaxed text-[#D8D4FE]">
                {activeProposal.project_summary}
              </p>
              <div className="flex flex-wrap items-center gap-3 border-t border-[#6A6292]/20 pt-3 text-[11px] text-[#8D87AB]">
                <span>{activeProposal.sections.length} seções sequenciais</span>
                <span>•</span>
                <span>{totalItems} itens planejados</span>
                <span>•</span>
                <span>{activeProposal.mapped_sources.length} fontes mapeadas</span>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between gap-3 pb-4">
              <div>
                <CardTitle className="text-base text-[#F4F3FA]">
                  Ementa & Conteúdo Estruturado ({activeProposal.sections.length}{" "}
                  Seções)
                </CardTitle>
                <p className="mt-1 text-xs text-[#8D87AB]">
                  Clique em cada seção para inspecionar a sequência planejada de
                  estudos, atividades e milestones
                </p>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={toggleExpandAll}
              >
                {areAllExpanded ? "Recolher Tudo" : "Expandir Tudo"}
              </Button>
            </CardHeader>
            <CardContent>
              <Accordion
                type="multiple"
                value={openSections}
                onValueChange={setOpenSections}
                className="space-y-2.5"
              >
                {activeProposal.sections.map((section) => (
                  <AccordionItem
                    key={section.order_index}
                    value={`section-${section.order_index}`}
                  >
                    <AccordionTrigger>
                      <div className="flex flex-1 flex-wrap items-center justify-between gap-2 pr-2">
                        <div className="text-left">
                          <span className="text-xs font-semibold uppercase tracking-wider text-[#8B7CFF]">
                            Seção {String(section.order_index).padStart(2, "0")}
                          </span>
                          <p className="text-sm font-semibold text-[#F4F3FA]">
                            {section.title}
                          </p>
                        </div>
                        <span className="text-xs text-[#8D87AB]">
                          {section.planned_items.length} itens
                        </span>
                      </div>
                    </AccordionTrigger>
                    <AccordionContent className="space-y-3">
                      <p className="text-xs leading-relaxed text-[#A39DC0]">
                        {section.summary}
                      </p>
                      <ol className="space-y-2">
                        {section.planned_items.map((item) => (
                          <li
                            key={item.order_index}
                            className="flex flex-col gap-1.5 rounded-lg border border-[#6A6292]/20 bg-[#141322] p-3"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="text-xs font-semibold text-[#F4F3FA]">
                                {section.order_index}.{item.order_index}{" "}
                                {item.title}
                              </span>
                              <ItemTypeBadge type={item.item_type} />
                            </div>
                            <p className="text-xs text-[#938DB2]">
                              {item.objective}
                            </p>
                          </li>
                        ))}
                      </ol>
                    </AccordionContent>
                  </AccordionItem>
                ))}
              </Accordion>
            </CardContent>
          </Card>
        </div>

        {/* Coluna Direita: Parâmetros, Exclusões Explícitas, Fontes Curadas e Resumo */}
        <div className="space-y-5 lg:col-span-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">
                Parâmetros do Briefing
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs text-[#B6B0D2]">
              {briefing.parent_briefing_id && (
                <Badge variant="default" className="mb-1">
                  <GitFork className="h-3 w-3" />
                  Derivado via Fork
                </Badge>
              )}
              <p>
                <strong className="text-[#F4F3FA]">Tema: </strong>
                {briefing.topic}
              </p>
              <p>
                <strong className="text-[#F4F3FA]">Objetivo: </strong>
                {briefing.practical_goal}
              </p>
              <p>
                <strong className="text-[#F4F3FA]">Escala: </strong>
                {SCALE_LABELS[briefing.project_scale]}
              </p>
              <div>
                <p className="mb-1.5 font-semibold text-[#F4F3FA]">Stack:</p>
                <div className="flex flex-wrap gap-1.5">
                  {stackChips.map((chip) => (
                    <Badge key={chip} variant="secondary">
                      {chip}
                    </Badge>
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm font-semibold">
                <ShieldOff className="h-4 w-4 text-[#8B7CFF]" />
                <span>Exclusões Explícitas</span>
              </CardTitle>
              <p className="text-[11px] text-[#7D779C]">
                Tópicos deliberadamente omitidos conforme seu perfil
              </p>
            </CardHeader>
            <CardContent className="space-y-3">
              {activeProposal.explicit_exclusions.map((exclusion, idx) => (
                <div
                  key={`${exclusion.topic}-${idx}`}
                  className="rounded-lg border border-[#6A6292]/20 bg-[#100F1B] p-3 text-xs"
                >
                  <p className="font-medium text-[#D8D4FE]">
                    ✕ {exclusion.topic}
                  </p>
                  <p className="mt-1 text-[11px] leading-relaxed text-[#8D87AB]">
                    {exclusion.reason}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">
                Fontes Curadas & Referências
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {activeProposal.mapped_sources.map((source, idx) => (
                <div
                  key={`${source.title}-${idx}`}
                  className="space-y-1.5 rounded-lg border border-[#6A6292]/20 bg-[#100F1B] p-3 text-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    {source.url ? (
                      <a
                        href={source.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-medium text-[#D8D4FE] hover:text-white hover:underline"
                      >
                        <span>{source.title}</span>
                        <ExternalLink className="h-3 w-3 shrink-0" />
                      </a>
                    ) : (
                      <span className="font-medium text-[#D8D4FE]">
                        {source.title}
                      </span>
                    )}
                  </div>
                  <Badge
                    variant={
                      source.source_kind === "INGESTED_SOURCE"
                        ? "new"
                        : "progress"
                    }
                    className="text-[10px]"
                  >
                    {source.source_kind === "INGESTED_SOURCE"
                      ? "Fonte Aberta"
                      : "Referência Curada"}
                  </Badge>
                  <p className="text-[11px] leading-relaxed text-[#8D87AB]">
                    {source.rationale}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Modais de Ajuste (Alt10) e Fork */}
      <AdjustProposalModal
        open={isAdjustOpen}
        onOpenChange={setIsAdjustOpen}
        versionNumber={activeProposal.version_number}
        isSubmitting={feedbackMutation.isPending}
        error={feedbackMutation.error}
        onSubmitFeedback={handleSubmitFeedback}
      />

      <ForkBriefingModal
        open={isForkOpen}
        onOpenChange={setIsForkOpen}
        sourceBriefing={briefing}
        isSubmitting={forkMutation.isPending}
        error={forkMutation.error}
        onConfirmFork={handleFork}
      />
    </div>
  );
}
