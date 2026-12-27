import {
  AlertCircle,
  Archive,
  ArrowLeft,
  ArrowRight,
  BookOpen,
  Check,
  CheckCircle2,
  Circle,
  CircleDot,
  ExternalLink,
  Flag,
  GraduationCap,
  Link2,
  Loader2,
  Lock,
  Save,
  Sparkles,
  StickyNote,
  Wrench,
} from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { TrackOutlineSidebar } from "@/features/learning-paths/components/TrackOutlineSidebar";
import {
  useLearningPath,
  useUpdateItemProgressMutation,
} from "@/features/learning-paths/hooks/useLearningPaths";
import {
  findRecommendedNextItem,
  flattenUnlockedItems,
  getItemProgressMeta,
  getItemTypeMeta,
  isPathMutable,
  type FlattenedSectionItem,
} from "@/features/learning-paths/lib/path-helpers";
import { ApiError } from "@/lib/api-client";
import type {
  ItemProgressStatus,
  LearningPathDetail,
  PathSection,
  SectionItem,
  UpdateItemProgressRequest,
} from "@/lib/types";
import { cn } from "@/lib/utils";

const STATUS_ACTIONS: Array<{
  value: ItemProgressStatus;
  label: string;
}> = [
  { value: "TODO", label: "A fazer" },
  { value: "IN_PROGRESS", label: "Em progresso" },
  { value: "DONE", label: "Concluído" },
];

function isValidHttpUrl(value: string): boolean {
  try {
    const parsed = new URL(value);
    return parsed.protocol === "http:" || parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function TopicWorkspacePage() {
  const { pathId, itemId } = useParams<{ pathId: string; itemId: string }>();
  const { data: path, isLoading, isError } = useLearningPath(pathId);

  if (isLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-[#938DB2]">
        Carregando workspace de estudo...
      </div>
    );
  }

  if (isError || !path) {
    return (
      <div className="mx-auto max-w-2xl p-8">
        <Card className="border-red-500/35">
          <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
            <AlertCircle className="h-7 w-7 text-red-400" />
            <p className="text-sm font-medium text-[#F4F3FA]">
              Não foi possível carregar esta trilha.
            </p>
            <Button asChild size="sm" variant="outline">
              <Link to="/paths">Voltar para Minhas Trilhas</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  const unlockedEntries = flattenUnlockedItems(path);
  const currentIndex = unlockedEntries.findIndex(
    (entry) => entry.item.id === itemId,
  );
  const activeEntry = currentIndex >= 0 ? unlockedEntries[currentIndex] : null;
  const prevEntry = currentIndex > 0 ? unlockedEntries[currentIndex - 1] : null;
  const nextEntry =
    currentIndex >= 0 && currentIndex < unlockedEntries.length - 1
      ? unlockedEntries[currentIndex + 1]
      : null;

  if (!activeEntry) {
    const recommended = findRecommendedNextItem(path);
    return (
      <div className="flex min-h-[calc(100vh-4rem)] flex-col lg:flex-row">
        <TrackOutlineSidebar path={path} activeItemId="" />
        <div className="flex flex-1 items-center justify-center p-8">
          <Card className="max-w-md border-[#6A6292]/35">
            <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
              <Lock className="h-8 w-8 text-[#8B7CFF]" />
              <h1 className="font-display text-2xl text-[#F4F3FA]">
                Item indisponível ou bloqueado
              </h1>
              <p className="text-xs leading-relaxed text-[#938DB2]">
                Este item pode pertencer a uma seção ainda bloqueada ou não
                existir nesta trilha. Conclua 100% da seção anterior para
                desbloquear os próximos módulos.
              </p>
              <div className="flex flex-wrap justify-center gap-2 pt-2">
                <Button asChild size="sm" variant="outline">
                  <Link to={`/paths/${path.id}`}>Voltar ao Hub da Trilha</Link>
                </Button>
                {recommended && (
                  <Button asChild size="sm">
                    <Link to={`/paths/${path.id}/items/${recommended.item.id}`}>
                      Ir para item liberado
                    </Link>
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    );
  }

  return (
    <TopicWorkspaceContent
      key={activeEntry.item.id}
      path={path}
      activeSection={activeEntry.section}
      activeItem={activeEntry.item}
      prevEntry={prevEntry}
      nextEntry={nextEntry}
    />
  );
}

interface TopicWorkspaceContentProps {
  path: LearningPathDetail;
  activeSection: PathSection;
  activeItem: SectionItem;
  prevEntry: FlattenedSectionItem | null;
  nextEntry: FlattenedSectionItem | null;
}

function TopicWorkspaceContent({
  path,
  activeSection,
  activeItem,
  prevEntry,
  nextEntry,
}: TopicWorkspaceContentProps) {
  const progressMutation = useUpdateItemProgressMutation(path.id);

  const [notesDraft, setNotesDraft] = useState(
    () => activeItem.progress.notes ?? "",
  );
  const [deliverableDraft, setDeliverableDraft] = useState(
    () => activeItem.progress.deliverable_url ?? "",
  );
  const [formValidationError, setFormValidationError] = useState<string | null>(
    null,
  );
  const [saveFeedback, setSaveFeedback] = useState<string | null>(null);
  const [unlockedBanner, setUnlockedBanner] = useState<{
    section: PathSection;
    firstItemId?: string;
  } | null>(null);
  const [completedBanner, setCompletedBanner] = useState(false);

  const mutable = isPathMutable(path.status);
  const typeMeta = getItemTypeMeta(activeItem.item_type);
  const progressMeta = getItemProgressMeta(activeItem.progress.status);
  const supportsDeliverable =
    activeItem.item_type === "ACTIVITY" || activeItem.item_type === "MILESTONE";

  const ingestedSources = activeItem.resources.filter(
    (resource) => resource.source_kind === "INGESTED_SOURCE",
  );
  const curatedReferences = activeItem.resources.filter(
    (resource) => resource.source_kind === "CURATED_REFERENCE",
  );

  const apiError =
    progressMutation.error instanceof ApiError
      ? progressMutation.error.message
      : progressMutation.error instanceof Error
        ? progressMutation.error.message
        : null;

  const inspectUnlockTransition = (
    previousUnlockedIds: Set<string>,
    previousStatus: string,
    updatedSections: PathSection[],
    updatedStatus: string,
  ) => {
    const newlyUnlocked = updatedSections.find(
      (section) =>
        section.lock_status === "UNLOCKED" &&
        !previousUnlockedIds.has(section.id),
    );
    if (newlyUnlocked) {
      setUnlockedBanner({
        section: newlyUnlocked,
        firstItemId: newlyUnlocked.items[0]?.id,
      });
    }
    if (previousStatus !== "COMPLETED" && updatedStatus === "COMPLETED") {
      setCompletedBanner(true);
    }
  };

  const handleStatusChange = async (nextStatus: ItemProgressStatus) => {
    if (!mutable || nextStatus === activeItem.progress.status) return;
    setFormValidationError(null);
    setSaveFeedback(null);

    const prevUnlockedIds = new Set(
      path.sections
        .filter((s) => s.lock_status === "UNLOCKED")
        .map((s) => s.id),
    );
    const prevPathStatus = path.status;

    try {
      const updatedPath = await progressMutation.mutateAsync({
        itemId: activeItem.id,
        payload: { status: nextStatus },
      });
      setSaveFeedback("Status atualizado.");
      inspectUnlockTransition(
        prevUnlockedIds,
        prevPathStatus,
        updatedPath.sections,
        updatedPath.status,
      );
    } catch {
      // Erro exibido via `progressMutation.error`
    }
  };

  const handleSaveDetails = async (event: FormEvent) => {
    event.preventDefault();
    if (!mutable) return;
    setFormValidationError(null);
    setSaveFeedback(null);

    const trimmedNotes = notesDraft.trim();
    const payload: UpdateItemProgressRequest = {
      notes: trimmedNotes.length > 0 ? trimmedNotes : null,
    };

    if (supportsDeliverable) {
      const trimmedUrl = deliverableDraft.trim();
      if (trimmedUrl.length > 0 && !isValidHttpUrl(trimmedUrl)) {
        setFormValidationError(
          "Informe uma URL válida começando com http:// ou https://.",
        );
        return;
      }
      payload.deliverable_url = trimmedUrl.length > 0 ? trimmedUrl : null;
    }

    try {
      await progressMutation.mutateAsync({
        itemId: activeItem.id,
        payload,
      });
      setSaveFeedback(
        supportsDeliverable
          ? "Notas e link de entrega salvos com sucesso."
          : "Anotações salvas com sucesso.",
      );
    } catch {
      // Erro exibido via `progressMutation.error`
    }
  };

  return (
    <div className="flex min-h-[calc(100vh-3.5rem)] flex-col lg:flex-row">
      {/* Sidebar contextual secundária da trilha (06-TopicWorkspace.png) */}
      <TrackOutlineSidebar path={path} activeItemId={activeItem.id} />

      {/* Área central + painel de execução */}
      <div className="flex-1 overflow-y-auto px-5 py-6 lg:px-8">
        <div className="mx-auto max-w-5xl space-y-6">
          {/* Banners de estado e desbloqueio */}
          {!mutable && (
            <div
              role="status"
              className="flex items-start gap-2.5 rounded-xl border border-[#636363]/55 bg-[#191822] px-4 py-3 text-xs text-[#C4BEE0]"
            >
              <Archive className="mt-0.5 h-4 w-4 shrink-0 text-[#A3A3A3]" />
              <span>
                {path.status === "ARCHIVED"
                  ? "Trilha Arquivada — modo somente leitura. Não é possível alterar status, notas ou entregas."
                  : "Trilha Finalizada (100%) — modo somente leitura para consulta e portfólio."}
              </span>
            </div>
          )}

          {unlockedBanner && (
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#00A63E]/50 bg-[#00A63E]/15 px-4 py-3 text-xs text-[#DCFCE7]"
            >
              <div className="flex items-center gap-2.5">
                <Sparkles className="h-4 w-4 shrink-0 text-[#4ADE80]" />
                <span>
                  Nova seção desbloqueada:{" "}
                  <strong>
                    Seção {unlockedBanner.section.order_index} —{" "}
                    {unlockedBanner.section.title}
                  </strong>
                  !
                </span>
              </div>
              {unlockedBanner.firstItemId && (
                <Button asChild size="sm" variant="secondary">
                  <Link
                    to={`/paths/${path.id}/items/${unlockedBanner.firstItemId}`}
                  >
                    <span>Ir para a nova seção</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </Button>
              )}
            </div>
          )}

          {completedBanner && (
            <div
              role="status"
              className="flex items-center gap-2.5 rounded-xl border border-[#8B7CFF]/60 bg-[#5240E2]/20 px-4 py-3 text-xs text-[#E9E6FF]"
            >
              <Sparkles className="h-4 w-4 shrink-0 text-[#8B7CFF]" />
              <span>
                Parabéns! Você concluiu 100% de todos os itens e finalizou a
                trilha <strong>{path.title}</strong>.
              </span>
            </div>
          )}

          {/* Barra superior do item */}
          <header className="space-y-4 border-b border-[#6A6292]/20 pb-5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-medium text-[#8D87AB]">
                Seção {activeSection.order_index} · {activeSection.title}
              </span>
              <span
                className={cn(
                  "inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[10px] font-semibold",
                  typeMeta.chipClass,
                )}
              >
                {activeItem.item_type === "STUDY" ? (
                  <BookOpen className="h-3 w-3" />
                ) : activeItem.item_type === "ACTIVITY" ? (
                  <Wrench className="h-3 w-3" />
                ) : (
                  <Flag className="h-3 w-3" />
                )}
                {typeMeta.label}
              </span>
              <Badge variant={progressMeta.badgeVariant}>
                {progressMeta.label}
              </Badge>
            </div>

            <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
              <h1 className="font-display text-3xl tracking-tight text-[#F4F3FA]">
                {activeItem.title}
              </h1>

              {/* Controle rápido de status (TODO | IN_PROGRESS | DONE) */}
              <div
                role="group"
                aria-label="Status do item"
                className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-[#6A6292]/35 bg-[#11101C] p-1"
              >
                {STATUS_ACTIONS.map((option) => {
                  const isSelected = activeItem.progress.status === option.value;
                  return (
                    <button
                      key={option.value}
                      type="button"
                      disabled={!mutable || progressMutation.isPending}
                      onClick={() => void handleStatusChange(option.value)}
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition-colors cursor-pointer disabled:cursor-not-allowed disabled:opacity-50",
                        isSelected
                          ? option.value === "DONE"
                            ? "bg-[#00A63E]/25 text-[#4ADE80]"
                            : option.value === "IN_PROGRESS"
                              ? "bg-[#A6A300]/25 text-[#EAB308]"
                              : "bg-[#5240E2]/30 text-[#D8D4FE]"
                          : "text-[#938DB2] hover:bg-[#1A182B] hover:text-[#F4F3FA]",
                      )}
                    >
                      {option.value === "DONE" ? (
                        <CheckCircle2 className="h-3.5 w-3.5" />
                      ) : option.value === "IN_PROGRESS" ? (
                        <CircleDot className="h-3.5 w-3.5" />
                      ) : (
                        <Circle className="h-3.5 w-3.5" />
                      )}
                      <span>{option.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          </header>

          {/* Grid principal: Conteúdo Contextual Bridge (7 cols) + Execução/Notas (5 cols) */}
          <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
            <div className="space-y-6 xl:col-span-7">
              {/* RENDERIZAÇÃO ESPECÍFICA POR ITEM_TYPE */}
              {activeItem.item_type === "STUDY" && (
                <>
                  <Card className="border-[#5240E2]/35 bg-[#141226]">
                    <CardHeader className="pb-2">
                      <CardTitle className="flex items-center gap-2 text-sm font-semibold text-[#D8D4FE]">
                        <BookOpen className="h-4 w-4 text-[#8B7CFF]" />
                        <span>Ponte Conceitual (Contextual Bridge)</span>
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p className="whitespace-pre-line text-sm leading-relaxed text-[#E7E4F8]">
                        {activeItem.conceptual_bridge ??
                          "Use as fontes curadas abaixo para dominar este tópico dentro do contexto do seu projeto."}
                      </p>
                    </CardContent>
                  </Card>

                  {/* Fontes Abertas & Documentação (INGESTED_SOURCE) */}
                  <section
                    aria-labelledby="ingested-sources-heading"
                    className="space-y-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <h2
                        id="ingested-sources-heading"
                        className="flex items-center gap-2 text-sm font-semibold text-[#D8D4FE]"
                      >
                        <BookOpen className="h-4 w-4 text-[#8B7CFF]" />
                        <span>Fontes Abertas & Documentação</span>
                      </h2>
                      <Badge variant="default">INGESTED_SOURCE</Badge>
                    </div>

                    {ingestedSources.length === 0 ? (
                      <Card className="border-dashed border-[#6A6292]/30">
                        <CardContent className="py-5 text-xs text-[#8D87AB]">
                          Nenhuma fonte aberta cadastrada para este item.
                        </CardContent>
                      </Card>
                    ) : (
                      <div className="space-y-3">
                        {ingestedSources.map((source) => (
                          <Card
                            key={source.id}
                            className="border-[#5240E2]/35 bg-[#121122]"
                          >
                            <CardContent className="space-y-2 p-4">
                              <div className="flex flex-wrap items-start justify-between gap-2">
                                <div className="space-y-1">
                                  <Badge variant="default" className="text-[10px]">
                                    Fonte Aberta
                                  </Badge>
                                  <h3 className="text-sm font-semibold text-[#F4F3FA]">
                                    {source.title}
                                  </h3>
                                </div>
                                {source.url && (
                                  <Button
                                    asChild
                                    size="sm"
                                    variant="secondary"
                                  >
                                    <a
                                      href={source.url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                    >
                                      <span>Acessar Fonte</span>
                                      <ExternalLink className="h-3.5 w-3.5" />
                                    </a>
                                  </Button>
                                )}
                              </div>
                              <p className="text-xs leading-relaxed text-[#A9A3C7]">
                                {source.relevance_note}
                              </p>
                            </CardContent>
                          </Card>
                        ))}
                      </div>
                    )}
                  </section>

                  {/* Referências Curadas / Cursos & Livros Pagos (CURATED_REFERENCE) */}
                  <section
                    aria-labelledby="curated-refs-heading"
                    className="space-y-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <h2
                        id="curated-refs-heading"
                        className="flex items-center gap-2 text-sm font-semibold text-amber-200"
                      >
                        <GraduationCap className="h-4 w-4 text-amber-300" />
                        <span>Referências Curadas & Cursos Pagos</span>
                      </h2>
                      <Badge variant="progress">CURATED_REFERENCE</Badge>
                    </div>

                    {curatedReferences.length === 0 ? (
                      <Card className="border-dashed border-[#6A6292]/30">
                        <CardContent className="py-5 text-xs text-[#8D87AB]">
                          Nenhuma referência externa paga recomendada para este
                          item.
                        </CardContent>
                      </Card>
                    ) : (
                      <div className="space-y-3">
                        {curatedReferences.map((ref) => (
                          <Card
                            key={ref.id}
                            className="border-amber-500/35 bg-[#17141F]"
                          >
                            <CardContent className="space-y-2.5 p-4">
                              <div className="flex flex-wrap items-start justify-between gap-2">
                                <div className="space-y-1">
                                  <Badge
                                    variant="progress"
                                    className="text-[10px]"
                                  >
                                    Referência Curada · Externa/Paga
                                  </Badge>
                                  <h3 className="text-sm font-semibold text-[#F4F3FA]">
                                    {ref.title}
                                  </h3>
                                </div>
                                {ref.url && (
                                  <Button asChild size="sm" variant="outline">
                                    <a
                                      href={ref.url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                    >
                                      <span>Ver Referência</span>
                                      <ExternalLink className="h-3.5 w-3.5" />
                                    </a>
                                  </Button>
                                )}
                              </div>

                              <div className="grid grid-cols-1 gap-2 rounded-lg border border-amber-500/20 bg-[#100E18] p-3 text-xs sm:grid-cols-2">
                                <div>
                                  <p className="text-[10px] font-semibold uppercase tracking-wider text-[#8D87AB]">
                                    Provedor / Autor
                                  </p>
                                  <p className="mt-0.5 font-medium text-[#F4F3FA]">
                                    {ref.provider ?? "Referência externa"}
                                  </p>
                                </div>
                                <div>
                                  <p className="text-[10px] font-semibold uppercase tracking-wider text-[#8D87AB]">
                                    Escopo Recomendado
                                  </p>
                                  <p className="mt-0.5 font-medium text-amber-200">
                                    {ref.recommended_scope ??
                                      "Capítulos alinhados ao tópico"}
                                  </p>
                                </div>
                              </div>

                              <p className="text-xs leading-relaxed text-[#A9A3C7]">
                                {ref.relevance_note}
                              </p>
                            </CardContent>
                          </Card>
                        ))}
                      </div>
                    )}
                  </section>
                </>
              )}

              {activeItem.item_type === "ACTIVITY" && (
                <>
                  <Card className="border-emerald-500/35 bg-[#11191D]">
                    <CardHeader className="pb-2">
                      <CardTitle className="flex items-center gap-2 text-sm font-semibold text-emerald-200">
                        <Wrench className="h-4 w-4 text-emerald-400" />
                        <span>Instruções da Atividade Prática</span>
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p className="whitespace-pre-line text-sm leading-relaxed text-[#E4F4EE]">
                        {activeItem.instructions ??
                          "Execute esta atividade prática e registre o link ou anotações no painel ao lado."}
                      </p>
                    </CardContent>
                  </Card>

                  {activeItem.criteria && activeItem.criteria.length > 0 && (
                    <Card>
                      <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-semibold text-[#D8D4FE]">
                          Checklist de Critérios
                        </CardTitle>
                      </CardHeader>
                      <CardContent>
                        <ul className="space-y-2.5">
                          {activeItem.criteria.map((criterion, index) => (
                            <li
                              key={`${activeItem.id}-criterion-${index}`}
                              className="flex items-start gap-2.5 rounded-lg border border-[#6A6292]/20 bg-[#100F1B] px-3 py-2.5 text-xs text-[#D8D4FE]"
                            >
                              <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                              <span>{criterion}</span>
                            </li>
                          ))}
                        </ul>
                      </CardContent>
                    </Card>
                  )}
                </>
              )}

              {activeItem.item_type === "MILESTONE" && (
                <>
                  <Card className="border-amber-500/40 bg-[#1A151D]">
                    <CardHeader className="pb-2">
                      <CardTitle className="flex items-center gap-2 text-sm font-semibold text-amber-200">
                        <Flag className="h-4 w-4 text-amber-300" />
                        <span>Entregável do Marco do Projeto</span>
                      </CardTitle>
                    </CardHeader>
                    <CardContent>
                      <p className="whitespace-pre-line text-sm leading-relaxed text-[#F4ECE1]">
                        {activeItem.deliverable_description ??
                          "Consolide o marco desta seção no seu projeto prático e vincule o link de entrega."}
                      </p>
                    </CardContent>
                  </Card>

                  {activeItem.criteria && activeItem.criteria.length > 0 && (
                    <Card>
                      <CardHeader className="pb-2">
                        <CardTitle className="text-sm font-semibold text-[#D8D4FE]">
                          Critérios de Aceite do Marco
                        </CardTitle>
                      </CardHeader>
                      <CardContent>
                        <ul className="space-y-2.5">
                          {activeItem.criteria.map((criterion, index) => (
                            <li
                              key={`${activeItem.id}-milestone-criterion-${index}`}
                              className="flex items-start gap-2.5 rounded-lg border border-amber-500/20 bg-[#100F1B] px-3 py-2.5 text-xs text-[#D8D4FE]"
                            >
                              <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-300" />
                              <span>{criterion}</span>
                            </li>
                          ))}
                        </ul>
                      </CardContent>
                    </Card>
                  )}
                </>
              )}
            </div>

            {/* Painel lateral direito: Anotações + Link de Entrega (somente ACTIVITY/MILESTONE) */}
            <div className="space-y-5 xl:col-span-5">
              <Card>
                <CardHeader className="pb-3">
                  <CardTitle className="flex items-center gap-2 text-sm font-semibold">
                    <StickyNote className="h-4 w-4 text-[#8B7CFF]" />
                    <span>
                      {supportsDeliverable
                        ? "Notas & Entrega Prática"
                        : "Minhas Anotações de Estudo"}
                    </span>
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleSaveDetails} className="space-y-4">
                    {(apiError || formValidationError) && (
                      <div
                        role="alert"
                        className="flex items-start gap-2 rounded-lg border border-red-500/40 bg-red-500/12 px-3 py-2 text-xs text-red-200"
                      >
                        <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
                        <span>{formValidationError ?? apiError}</span>
                      </div>
                    )}

                    {saveFeedback && !apiError && !formValidationError && (
                      <div
                        role="status"
                        className="flex items-center gap-2 rounded-lg border border-[#00A63E]/40 bg-[#00A63E]/15 px-3 py-2 text-xs text-[#4ADE80]"
                      >
                        <CheckCircle2 className="h-4 w-4 shrink-0" />
                        <span>{saveFeedback}</span>
                      </div>
                    )}

                    <div className="space-y-1.5">
                      <Label htmlFor="item-notes">Anotações pessoais</Label>
                      <Textarea
                        id="item-notes"
                        rows={6}
                        disabled={!mutable || progressMutation.isPending}
                        value={notesDraft}
                        onChange={(e) => setNotesDraft(e.target.value)}
                        placeholder="Registre aprendizados, dúvidas, decisões técnicas ou comandos úteis..."
                      />
                    </div>

                    {supportsDeliverable ? (
                      <div className="space-y-1.5">
                        <Label
                          htmlFor="item-deliverable-url"
                          className="inline-flex items-center gap-1.5"
                        >
                          <Link2 className="h-3.5 w-3.5 text-[#8B7CFF]" />
                          <span>Link da entrega (repositório, PR ou demo)</span>
                        </Label>
                        <Input
                          id="item-deliverable-url"
                          type="url"
                          disabled={!mutable || progressMutation.isPending}
                          value={deliverableDraft}
                          onChange={(e) => setDeliverableDraft(e.target.value)}
                          placeholder="https://github.com/seu-usuario/projeto"
                        />
                        {activeItem.progress.deliverable_url && (
                          <a
                            href={activeItem.progress.deliverable_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-[11px] font-medium text-[#8B7CFF] hover:text-[#D8D4FE] hover:underline"
                          >
                            <span>Abrir entrega salva</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    ) : (
                      <p className="rounded-lg border border-[#6A6292]/20 bg-[#100F1B] px-3 py-2 text-[11px] text-[#8D87AB]">
                        Itens do tipo <strong>STUDY</strong> registram apenas
                        status e anotações pessoais — links de entrega ficam
                        disponíveis nas atividades práticas e marcos do projeto.
                      </p>
                    )}

                    <Button
                      type="submit"
                      disabled={!mutable || progressMutation.isPending}
                      className="w-full"
                    >
                      {progressMutation.isPending ? (
                        <>
                          <Loader2 className="h-4 w-4 animate-spin" />
                          <span>Salvando...</span>
                        </>
                      ) : (
                        <>
                          <Save className="h-4 w-4" />
                          <span>
                            {supportsDeliverable
                              ? "Salvar Notas e Entrega"
                              : "Salvar Anotações"}
                          </span>
                        </>
                      )}
                    </Button>
                  </form>
                </CardContent>
              </Card>

              {/* Card de contexto do projeto */}
              <Card className="border-[#6A6292]/25 bg-[#12111D]/90">
                <CardHeader className="pb-2">
                  <CardTitle className="text-xs font-semibold uppercase tracking-wider text-[#8D87AB]">
                    Contexto do Projeto
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-xs leading-relaxed text-[#B4AED1]">
                    {path.project_specification}
                  </p>
                </CardContent>
              </Card>
            </div>
          </div>

          {/* Navegação Anterior / Próximo entre itens desbloqueados */}
          <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-[#6A6292]/20 pt-5">
            {prevEntry ? (
              <Button asChild variant="outline" size="sm">
                <Link to={`/paths/${path.id}/items/${prevEntry.item.id}`}>
                  <ArrowLeft className="h-4 w-4" />
                  <span className="max-w-[220px] truncate">
                    Anterior: {prevEntry.item.title}
                  </span>
                </Link>
              </Button>
            ) : (
              <Button asChild variant="outline" size="sm">
                <Link to={`/paths/${path.id}`}>
                  <ArrowLeft className="h-4 w-4" />
                  <span>Hub da Trilha</span>
                </Link>
              </Button>
            )}

            {nextEntry ? (
              <Button asChild size="sm">
                <Link to={`/paths/${path.id}/items/${nextEntry.item.id}`}>
                  <span className="max-w-[220px] truncate">
                    Próximo: {nextEntry.item.title}
                  </span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            ) : (
              <Button asChild variant="secondary" size="sm">
                <Link to={`/paths/${path.id}`}>
                  <span>Ver Roadmap Completo</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </Button>
            )}
          </footer>
        </div>
      </div>
    </div>
  );
}
