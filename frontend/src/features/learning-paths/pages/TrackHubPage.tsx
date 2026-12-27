import {
  AlertCircle,
  Archive,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  ChevronRight,
  Circle,
  CircleDot,
  ExternalLink,
  Flag,
  FolderKanban,
  GitFork,
  GraduationCap,
  Layers,
  Lock,
  Sparkles,
  Wrench,
} from "lucide-react";
import { useState } from "react";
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
import { Progress } from "@/components/ui/progress";
import { ForkBriefingModal } from "@/features/briefings/components/ForkBriefingModal";
import {
  useBriefing,
  useForkBriefingMutation,
} from "@/features/briefings/hooks/useBriefings";
import { ArchivePathDialog } from "@/features/learning-paths/components/ArchivePathDialog";
import {
  useArchiveLearningPathMutation,
  useLearningPath,
} from "@/features/learning-paths/hooks/useLearningPaths";
import {
  collectUnlockedMilestones,
  collectUnlockedResources,
  findRecommendedNextItem,
  formatShortDate,
  getItemProgressMeta,
  getItemTypeMeta,
  getPathStatusMeta,
  isPathMutable,
  progressPercent,
} from "@/features/learning-paths/lib/path-helpers";
import type { ForkBriefingRequest, ItemType } from "@/lib/types";
import { cn } from "@/lib/utils";

function ItemTypeIcon({ type }: { type: ItemType }) {
  if (type === "STUDY") return <BookOpen className="h-3.5 w-3.5" />;
  if (type === "ACTIVITY") return <Wrench className="h-3.5 w-3.5" />;
  return <Flag className="h-3.5 w-3.5" />;
}

export function TrackHubPage() {
  const { pathId } = useParams<{ pathId: string }>();
  const navigate = useNavigate();

  const [archiveOpen, setArchiveOpen] = useState(false);
  const [forkOpen, setForkOpen] = useState(false);

  const { data: path, isLoading, isError } = useLearningPath(pathId);
  const { data: sourceBriefing } = useBriefing(path?.briefing_id);
  const archiveMutation = useArchiveLearningPathMutation(pathId ?? "");
  const forkMutation = useForkBriefingMutation(path?.briefing_id ?? "");

  if (isLoading) {
    return (
      <div className="mx-auto max-w-6xl py-16 text-center text-sm text-[#938DB2]">
        Carregando trilha congelada...
      </div>
    );
  }

  if (isError || !path) {
    return (
      <div className="mx-auto max-w-3xl py-12">
        <Card className="border-red-500/35">
          <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
            <AlertCircle className="h-7 w-7 text-red-400" />
            <p className="text-sm font-medium text-[#F4F3FA]">
              Não foi possível localizar esta trilha.
            </p>
            <Button asChild size="sm" variant="outline">
              <Link to="/paths">Voltar para Minhas Trilhas</Link>
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  const statusMeta = getPathStatusMeta(path);
  const mutable = isPathMutable(path.status);
  const pct = progressPercent(path.completed_items, path.total_items);
  const nextEntry = findRecommendedNextItem(path);
  const unlockedResources = collectUnlockedResources(path);
  const unlockedMilestones = collectUnlockedMilestones(path);
  const unlockedSections = path.sections.filter(
    (section) => section.lock_status === "UNLOCKED",
  );
  const defaultOpenSections = unlockedSections.map((section) => section.id);

  const handleConfirmArchive = async () => {
    await archiveMutation.mutateAsync();
    setArchiveOpen(false);
  };

  const handleConfirmFork = async (overrides: ForkBriefingRequest) => {
    const response = await forkMutation.mutateAsync(overrides);
    setForkOpen(false);
    navigate(`/jobs/${response.job.id}`, {
      state: { briefingId: response.briefing.id },
    });
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Breadcrumb */}
      <nav
        aria-label="Navegação estrutural"
        className="flex flex-wrap items-center gap-1.5 text-xs text-[#8D87AB]"
      >
        <Link to="/paths" className="hover:text-[#D8D4FE]">
          Minhas Trilhas
        </Link>
        <ChevronRight className="h-3.5 w-3.5" />
        <span className="truncate font-medium text-[#D8D4FE]">{path.title}</span>
      </nav>

      {/* Cabeçalho da Trilha */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={statusMeta.variant}>{statusMeta.label}</Badge>
            <Badge variant="outline">
              <Layers className="h-3 w-3" />
              Snapshot Imutável
            </Badge>
          </div>
          <h1 className="font-display text-3xl tracking-tight text-[#F4F3FA] lg:text-4xl">
            {path.title}
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {nextEntry && (
            <Button asChild>
              <Link to={`/paths/${path.id}/items/${nextEntry.item.id}`}>
                <span>
                  {mutable ? "Continuar Estudo" : "Consultar Conteúdo"}
                </span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            </Button>
          )}

          <Button
            type="button"
            variant="outline"
            onClick={() => setForkOpen(true)}
            disabled={!sourceBriefing}
          >
            <GitFork className="h-4 w-4" />
            <span>Derivar (Fork)</span>
          </Button>

          {mutable && (
            <Button
              type="button"
              variant="outline"
              onClick={() => setArchiveOpen(true)}
              className="border-amber-500/35 text-amber-200 hover:bg-amber-500/10 hover:text-amber-100"
            >
              <Archive className="h-4 w-4" />
              <span>Arquivar Trilha</span>
            </Button>
          )}
        </div>
      </div>

      {/* Banner de estado somente leitura (ARCHIVED / COMPLETED) */}
      {path.status === "ARCHIVED" && (
        <div
          role="status"
          className="flex items-start gap-3 rounded-xl border border-[#636363]/55 bg-[#191822] px-4 py-3 text-xs text-[#C4BEE0]"
        >
          <Archive className="mt-0.5 h-4 w-4 shrink-0 text-[#A3A3A3]" />
          <div>
            <p className="font-semibold text-[#F4F3FA]">
              Trilha Arquivada — Modo Somente Leitura
            </p>
            <p className="mt-0.5 text-[#938DB2]">
              O registro de progresso, notas e entregas foi encerrado. Você
              ainda pode consultar todo o conteúdo desbloqueado ou criar um Fork
              para iniciar uma nova versão.
            </p>
          </div>
        </div>
      )}

      {path.status === "COMPLETED" && (
        <div
          role="status"
          className="flex items-start gap-3 rounded-xl border border-[#5240E2]/55 bg-[#5240E2]/15 px-4 py-3 text-xs text-[#D8D4FE]"
        >
          <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-[#8B7CFF]" />
          <div>
            <p className="font-semibold text-[#F4F3FA]">
              Trilha Concluída 100%
            </p>
            <p className="mt-0.5 text-[#C4BEE0]">
              Todos os itens e marcos práticos foram finalizados. A trilha
              permanece congelada em modo somente leitura para consulta e
              portfólio.
            </p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Coluna Principal (8 cols) */}
        <div className="space-y-6 lg:col-span-8">
          {/* Card: Projeto Prático Fio-Condutor (05-TrackHub.png) */}
          <Card className="border-[#5240E2]/40 bg-[#141226]">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-base font-semibold">
                <FolderKanban className="h-4 w-4 text-[#8B7CFF]" />
                <span>Projeto Prático Fio-Condutor</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm leading-relaxed text-[#D8D4FE]">
                {path.project_specification}
              </p>

              {unlockedMilestones.length > 0 && (
                <div className="space-y-2 border-t border-[#6A6292]/25 pt-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-[#8D87AB]">
                    Marcos Práticos Desbloqueados
                  </p>
                  <ul className="space-y-2">
                    {unlockedMilestones.map(({ section, item }) => {
                      const isDone = item.progress.status === "DONE";
                      return (
                        <li key={item.id}>
                          <Link
                            to={`/paths/${path.id}/items/${item.id}`}
                            className="flex items-center justify-between gap-3 rounded-xl border border-[#6A6292]/25 bg-[#100F1B] px-3.5 py-2.5 text-xs transition-colors hover:border-[#8B7CFF]/55"
                          >
                            <div className="flex min-w-0 items-center gap-2.5">
                              {isDone ? (
                                <CheckCircle2 className="h-4 w-4 shrink-0 text-[#4ADE80]" />
                              ) : (
                                <Flag className="h-4 w-4 shrink-0 text-amber-300" />
                              )}
                              <div className="min-w-0">
                                <p className="truncate font-medium text-[#F4F3FA]">
                                  {item.title}
                                </p>
                                <p className="text-[11px] text-[#7D779C]">
                                  Seção {section.order_index} ·{" "}
                                  {item.progress.deliverable_url
                                    ? "Entrega vinculada"
                                    : "Aguardando entrega"}
                                </p>
                              </div>
                            </div>
                            <ChevronRight className="h-4 w-4 shrink-0 text-[#7D779C]" />
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Roadmap Sequencial (UNLOCKED / LOCKED) */}
          <section aria-labelledby="roadmap-heading" className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2
                id="roadmap-heading"
                className="text-base font-semibold text-[#F4F3FA]"
              >
                Roadmap da Trilha
              </h2>
              <span className="text-xs text-[#8D87AB]">
                Progressão sequencial: conclua 100% de uma seção para liberar a
                próxima
              </span>
            </div>

            <div className="space-y-3">
              <Accordion
                type="multiple"
                defaultValue={defaultOpenSections}
                className="space-y-3"
              >
                {path.sections.map((section) => {
                  const isLocked = section.lock_status === "LOCKED";
                  const sectionPct = progressPercent(
                    section.completed_items,
                    section.total_items,
                  );

                  if (isLocked) {
                    return (
                      <div
                        key={section.id}
                        data-testid={`locked-section-${section.order_index}`}
                        className="rounded-xl border border-[#6A6292]/20 bg-[#0E0D17] px-4 py-4 opacity-85"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div className="space-y-1">
                            <div className="flex items-center gap-2">
                              <Lock className="h-4 w-4 text-[#7D779C]" />
                              <span className="text-[11px] font-semibold uppercase tracking-wider text-[#7D779C]">
                                Seção {section.order_index}
                              </span>
                              <Badge variant="archived">Bloqueada</Badge>
                            </div>
                            <h3 className="text-sm font-semibold text-[#B4AED1]">
                              {section.title}
                            </h3>
                            <p className="text-xs text-[#7D779C]">
                              {section.summary}
                            </p>
                          </div>

                          <span className="rounded-lg border border-[#6A6292]/20 bg-[#14131E] px-2.5 py-1 text-[11px] text-[#8D87AB]">
                            {section.total_items} itens
                          </span>
                        </div>

                        <p className="mt-3 border-t border-[#6A6292]/15 pt-2.5 text-[11px] text-[#7D779C]">
                          Conclua 100% da seção anterior para desbloquear esta
                          seção e acessar seus materiais e atividades.
                        </p>
                      </div>
                    );
                  }

                  return (
                    <AccordionItem
                      key={section.id}
                      value={section.id}
                      data-testid={`unlocked-section-${section.order_index}`}
                    >
                      <AccordionTrigger className="hover:no-underline">
                        <div className="flex flex-1 flex-wrap items-center justify-between gap-3 pr-2">
                          <div className="space-y-0.5 text-left">
                            <div className="flex items-center gap-2">
                              <span className="text-[11px] font-semibold uppercase tracking-wider text-[#8B7CFF]">
                                Seção {section.order_index}
                              </span>
                              <Badge
                                variant={
                                  sectionPct === 100 ? "new" : "default"
                                }
                              >
                                {sectionPct === 100
                                  ? "Concluída"
                                  : "Desbloqueada"}
                              </Badge>
                            </div>
                            <p className="text-sm font-semibold text-[#F4F3FA]">
                              {section.title}
                            </p>
                            <p className="text-xs font-normal text-[#938DB2]">
                              {section.summary}
                            </p>
                          </div>

                          <div className="flex items-center gap-2 text-xs text-[#938DB2]">
                            <span>
                              {section.completed_items}/{section.total_items}{" "}
                              itens
                            </span>
                            <span className="font-semibold text-[#D8D4FE]">
                              ({sectionPct}%)
                            </span>
                          </div>
                        </div>
                      </AccordionTrigger>

                      <AccordionContent>
                        <ul className="space-y-2">
                          {section.items.map((item) => {
                            const typeMeta = getItemTypeMeta(item.item_type);
                            const progressMeta = getItemProgressMeta(
                              item.progress.status,
                            );

                            return (
                              <li key={item.id}>
                                <Link
                                  to={`/paths/${path.id}/items/${item.id}`}
                                  className="group flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#6A6292]/25 bg-[#141322] px-3.5 py-3 transition-colors hover:border-[#8B7CFF]/60 hover:bg-[#19172C]"
                                >
                                  <div className="flex min-w-0 flex-1 items-start gap-3">
                                    <span className="mt-0.5 shrink-0">
                                      {item.progress.status === "DONE" ? (
                                        <CheckCircle2 className="h-4 w-4 text-[#4ADE80]" />
                                      ) : item.progress.status ===
                                        "IN_PROGRESS" ? (
                                        <CircleDot className="h-4 w-4 text-[#EAB308]" />
                                      ) : (
                                        <Circle className="h-4 w-4 text-[#6A6292]" />
                                      )}
                                    </span>
                                    <div className="min-w-0 space-y-1">
                                      <div className="flex flex-wrap items-center gap-2">
                                        <span
                                          className={cn(
                                            "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] font-semibold",
                                            typeMeta.chipClass,
                                          )}
                                        >
                                          <ItemTypeIcon type={item.item_type} />
                                          {typeMeta.label}
                                        </span>
                                        <Badge
                                          variant={progressMeta.badgeVariant}
                                        >
                                          {progressMeta.label}
                                        </Badge>
                                      </div>
                                      <p className="text-sm font-medium text-[#F4F3FA] group-hover:text-[#D8D4FE]">
                                        {item.title}
                                      </p>
                                      <p className="text-[11px] text-[#8D87AB]">
                                        {item.item_type === "STUDY"
                                          ? `${item.resources.length} recurso(s) curado(s)`
                                          : item.progress.deliverable_url
                                            ? "Link de entrega registrado"
                                            : `${item.criteria?.length ?? 0} critério(s) prático(s)`}
                                      </p>
                                    </div>
                                  </div>

                                  <span className="inline-flex items-center gap-1 text-xs font-medium text-[#8B7CFF] group-hover:text-[#D8D4FE]">
                                    <span>Abrir</span>
                                    <ChevronRight className="h-4 w-4" />
                                  </span>
                                </Link>
                              </li>
                            );
                          })}
                        </ul>
                      </AccordionContent>
                    </AccordionItem>
                  );
                })}
              </Accordion>
            </div>
          </section>
        </div>

        {/* Coluna Lateral Direita (4 cols) */}
        <div className="space-y-5 lg:col-span-4">
          {/* Resumo da Trilha */}
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">
                Resumo da Trilha
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[#938DB2]">Progresso Geral</span>
                  <span className="font-semibold text-[#D8D4FE]">{pct}%</span>
                </div>
                <Progress value={pct} className="h-2" />
                <p className="text-[11px] text-[#7D779C]">
                  {path.completed_items} de {path.total_items} itens concluídos
                </p>
              </div>

              <dl className="space-y-2 border-t border-[#6A6292]/20 pt-3 text-xs">
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Seções Liberadas</dt>
                  <dd className="font-semibold text-[#F4F3FA]">
                    {unlockedSections.length} / {path.sections.length}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Criada em</dt>
                  <dd className="text-[#D8D4FE]">
                    {formatShortDate(path.created_at)}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Última interação</dt>
                  <dd className="text-[#D8D4FE]">
                    {formatShortDate(path.updated_at)}
                  </dd>
                </div>
                {path.completed_at && (
                  <div className="flex items-center justify-between">
                    <dt className="text-[#938DB2]">Finalizada em</dt>
                    <dd className="text-[#4ADE80]">
                      {formatShortDate(path.completed_at)}
                    </dd>
                  </div>
                )}
                {path.archived_at && (
                  <div className="flex items-center justify-between">
                    <dt className="text-[#938DB2]">Arquivada em</dt>
                    <dd className="text-[#A3A3A3]">
                      {formatShortDate(path.archived_at)}
                    </dd>
                  </div>
                )}
              </dl>

              <Button asChild variant="outline" size="sm" className="w-full">
                <Link to={`/briefings/${path.briefing_id}/proposals`}>
                  Ver Proposta Aprovada de Origem
                </Link>
              </Button>
            </CardContent>
          </Card>

          {/* Material de Apoio & Links das seções desbloqueadas */}
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">
                Material de Apoio & Links
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {unlockedResources.length === 0 ? (
                <p className="text-xs text-[#8D87AB]">
                  Os recursos das seções desbloqueadas aparecerão aqui.
                </p>
              ) : (
                unlockedResources.slice(0, 8).map((resource) => {
                  const isCurated =
                    resource.source_kind === "CURATED_REFERENCE";
                  return (
                    <div
                      key={resource.id}
                      className="space-y-1.5 rounded-xl border border-[#6A6292]/25 bg-[#100F1B] p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <Badge
                          variant={isCurated ? "progress" : "default"}
                          className="text-[10px]"
                        >
                          {isCurated ? (
                            <>
                              <GraduationCap className="h-3 w-3" />
                              Curado · Pago
                            </>
                          ) : (
                            <>
                              <BookOpen className="h-3 w-3" />
                              Fonte Aberta
                            </>
                          )}
                        </Badge>
                        {resource.url && (
                          <a
                            href={resource.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            aria-label={`Abrir recurso ${resource.title}`}
                            className="inline-flex items-center gap-1 text-[11px] font-medium text-[#8B7CFF] hover:text-[#D8D4FE]"
                          >
                            <span>Abrir</span>
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                      <p className="text-xs font-semibold text-[#F4F3FA]">
                        {resource.title}
                      </p>
                      {isCurated && resource.provider && (
                        <p className="text-[11px] text-[#C4BEE0]">
                          Provedor: {resource.provider}
                        </p>
                      )}
                      {isCurated && resource.recommended_scope && (
                        <p className="text-[11px] text-[#938DB2]">
                          Escopo: {resource.recommended_scope}
                        </p>
                      )}
                      <p className="text-[11px] leading-relaxed text-[#7D779C]">
                        {resource.relevance_note}
                      </p>
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Modal de Arquivamento */}
      <ArchivePathDialog
        open={archiveOpen}
        onOpenChange={setArchiveOpen}
        pathTitle={path.title}
        isSubmitting={archiveMutation.isPending}
        error={archiveMutation.error}
        onConfirmArchive={handleConfirmArchive}
      />

      {/* Modal de Fork (reaproveitando o Briefing de origem) */}
      {sourceBriefing && (
        <ForkBriefingModal
          key={sourceBriefing.id}
          open={forkOpen}
          onOpenChange={setForkOpen}
          sourceBriefing={sourceBriefing}
          isSubmitting={forkMutation.isPending}
          error={forkMutation.error}
          onConfirmFork={handleConfirmFork}
        />
      )}
    </div>
  );
}
