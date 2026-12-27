import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Compass,
  FileClock,
  Flame,
  Plus,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useCurrentUser } from "@/features/auth/hooks/useAuth";
import { useBriefings } from "@/features/briefings/hooks/useBriefings";
import {
  learningPathQueryKeys,
  listLearningPaths,
} from "@/features/learning-paths/api/learning-paths-api";
import type { LearningPathSummary } from "@/lib/types";

function formatShortDate(iso: string): string {
  try {
    return new Intl.DateTimeFormat("pt-BR", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

function getPathBadge(path: LearningPathSummary): {
  label: string;
  variant: "new" | "progress" | "completed" | "archived";
} {
  if (path.status === "COMPLETED") {
    return { label: "Finalizado", variant: "completed" };
  }
  if (path.status === "ARCHIVED") {
    return { label: "Arquivado", variant: "archived" };
  }
  if (path.completed_items === 0) {
    return { label: "Novo", variant: "new" };
  }
  return { label: "Em Andamento", variant: "progress" };
}

function progressPercent(completed: number, total: number): number {
  if (total <= 0) return 0;
  return Math.round((completed / total) * 100);
}

export function HomePage() {
  const { data: user } = useCurrentUser();
  const { data: briefings = [] } = useBriefings();
  const { data: learningPaths = [] } = useQuery({
    queryKey: learningPathQueryKeys.list(),
    queryFn: () => listLearningPaths(),
  });

  const firstName = user?.name.split(/\s+/)[0] || "Estudante";
  const planningBriefings = briefings.filter((b) => b.status === "PLANNING");
  const activePaths = learningPaths.filter((p) => p.status === "ACTIVE");
  const completedPaths = learningPaths.filter((p) => p.status === "COMPLETED");

  const latestActivePath = activePaths[0];
  const latestPlanning = planningBriefings[0];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Coluna principal (8 cols) */}
        <div className="space-y-6 lg:col-span-8">
          <div>
            <h1 className="font-display text-4xl tracking-tight text-[#F4F3FA]">
              Olá, {firstName}!
            </h1>
            <p className="mt-1.5 text-sm text-[#938DB2]">
              O que podemos descobrir juntos hoje?
            </p>
          </div>

          {/* Últimas Atividades (03-Home.png) */}
          <section aria-labelledby="recent-heading" className="space-y-3">
            <h2
              id="recent-heading"
              className="text-sm font-semibold text-[#D8D4FE]"
            >
              Últimas Atividades
            </h2>

            <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-3">
              {/* Card 1: Trilha ativa mais recente */}
              <Card className="flex flex-col justify-between p-4">
                <div className="space-y-1.5">
                  <p className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#8B7CFF]">
                    <Compass className="h-3.5 w-3.5" />
                    Trilha em Andamento
                  </p>
                  <p className="line-clamp-2 text-sm font-semibold text-[#F4F3FA]">
                    {latestActivePath
                      ? latestActivePath.title
                      : "Nenhuma trilha ativa ainda"}
                  </p>
                  <p className="text-[11px] text-[#8D87AB]">
                    {latestActivePath
                      ? `${latestActivePath.completed_items}/${latestActivePath.total_items} itens concluídos`
                      : "Aprove uma proposta para iniciar"}
                  </p>
                </div>
                <Button
                  asChild
                  size="sm"
                  variant="secondary"
                  className="mt-4 w-full"
                >
                  <Link
                    to={
                      latestActivePath
                        ? `/paths/${latestActivePath.id}`
                        : "/briefings/new"
                    }
                  >
                    {latestActivePath ? "Continuar de onde parei" : "Criar Trilha"}
                  </Link>
                </Button>
              </Card>

              {/* Card 2: Briefing em planejamento */}
              <Card className="flex flex-col justify-between p-4">
                <div className="space-y-1.5">
                  <p className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#EAB308]">
                    <FileClock className="h-3.5 w-3.5" />
                    Rascunho em Planejamento
                  </p>
                  <p className="line-clamp-2 text-sm font-semibold text-[#F4F3FA]">
                    {latestPlanning
                      ? latestPlanning.topic
                      : "Nenhum rascunho pendente"}
                  </p>
                  <p className="text-[11px] text-[#8D87AB]">
                    {latestPlanning
                      ? `Atualizado em ${formatShortDate(latestPlanning.updated_at)}`
                      : "Todos os seus briefings estão em dia"}
                  </p>
                </div>
                <Button
                  asChild
                  size="sm"
                  variant="secondary"
                  className="mt-4 w-full"
                >
                  <Link
                    to={
                      latestPlanning
                        ? `/briefings/${latestPlanning.id}/proposals`
                        : "/planning"
                    }
                  >
                    {latestPlanning ? "Revisar Proposta" : "Ver Planejamentos"}
                  </Link>
                </Button>
              </Card>

              {/* Card 3: Nova Trilha */}
              <Card className="flex flex-col justify-between border-[#5240E2]/40 bg-[#151327] p-4">
                <div className="space-y-1.5">
                  <p className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#D8D4FE]">
                    <Sparkles className="h-3.5 w-3.5 text-[#8B7CFF]" />
                    Explorar Novas Ideias
                  </p>
                  <p className="text-sm font-semibold text-[#F4F3FA]">
                    Estruturar Novo Briefing
                  </p>
                  <p className="text-[11px] text-[#938DB2]">
                    Defina tema, stack e objetivo prático para gerar uma ementa
                    revisável.
                  </p>
                </div>
                <Button asChild size="sm" className="mt-4 w-full">
                  <Link to="/briefings/new">
                    <Plus className="h-3.5 w-3.5" />
                    <span>Nova Trilha</span>
                  </Link>
                </Button>
              </Card>
            </div>
          </section>

          {/* Tabela Trilhas Principais (03-Home.png + cores de ui_spec.md) */}
          <section aria-labelledby="paths-table-heading" className="space-y-3">
            <div className="flex items-center justify-between gap-3">
              <h2
                id="paths-table-heading"
                className="text-sm font-semibold text-[#D8D4FE]"
              >
                Trilhas Principais
              </h2>
              <div className="flex items-center gap-3">
                <Link
                  to="/paths"
                  className="text-xs font-medium text-[#8B7CFF] hover:text-[#D8D4FE] hover:underline"
                >
                  Ver Todas
                </Link>
                <Button asChild size="sm" variant="outline">
                  <Link to="/briefings/new">
                    <Plus className="h-3.5 w-3.5" />
                    <span>Nova Trilha</span>
                  </Link>
                </Button>
              </div>
            </div>

            <Card>
              <CardContent className="p-0">
                {learningPaths.length === 0 ? (
                  <div className="flex flex-col items-center justify-center gap-2 px-6 py-10 text-center">
                    <p className="text-sm font-medium text-[#D8D4FE]">
                      Você ainda não possui trilhas sintetizadas
                    </p>
                    <p className="text-xs text-[#8D87AB]">
                      Crie um briefing, revise a proposta e aprove para congelar
                      sua primeira trilha prática.
                    </p>
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#6A6292]/20 text-[10px] uppercase tracking-wider text-[#7D779C]">
                          <th className="px-5 py-3 font-semibold">Trilha</th>
                          <th className="px-4 py-3 font-semibold">Status</th>
                          <th className="px-4 py-3 font-semibold">
                            Última Interação
                          </th>
                          <th className="px-5 py-3 font-semibold">
                            Progresso Geral
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#6A6292]/15">
                        {learningPaths.slice(0, 5).map((path) => {
                          const badge = getPathBadge(path);
                          const pct = progressPercent(
                            path.completed_items,
                            path.total_items,
                          );
                          return (
                            <tr
                              key={path.id}
                              className="transition-colors hover:bg-[#19172A]/65"
                            >
                              <td className="px-5 py-3.5 font-medium text-[#F4F3FA]">
                                <Link
                                  to={`/paths/${path.id}`}
                                  className="hover:text-[#D8D4FE] hover:underline"
                                >
                                  {path.title}
                                </Link>
                              </td>
                              <td className="px-4 py-3.5">
                                <Badge variant={badge.variant}>
                                  {badge.label}
                                </Badge>
                              </td>
                              <td className="px-4 py-3.5 text-[#938DB2]">
                                {formatShortDate(path.updated_at)}
                              </td>
                              <td className="px-5 py-3.5">
                                <div className="flex items-center gap-3">
                                  <span className="w-9 text-right font-medium text-[#D8D4FE]">
                                    {pct}%
                                  </span>
                                  <Progress value={pct} className="h-1.5 w-24" />
                                </div>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </section>
        </div>

        {/* Coluna lateral direita (4 cols): Resumo Real + Projetos Ativos */}
        <div className="space-y-5 lg:col-span-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between pb-3">
              <CardTitle className="text-sm font-semibold">
                Resumo & Progresso
              </CardTitle>
              <Badge variant="soon" className="text-[10px]">
                Streak · v2
              </Badge>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex items-center gap-3 rounded-xl border border-[#6A6292]/25 bg-[#100F1B] p-3.5">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#5240E2]/20 text-[#8B7CFF]">
                  <Flame className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-xs font-semibold text-[#D8D4FE]">
                    Ofensiva diária em breve
                  </p>
                  <p className="text-[11px] text-[#7D779C]">
                    Telemetria de tempo e streak entram no pós-MVP.
                  </p>
                </div>
              </div>

              <dl className="space-y-2.5 border-t border-[#6A6292]/20 pt-3 text-xs">
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Briefings em Planejamento</dt>
                  <dd className="font-semibold text-[#F4F3FA]">
                    {planningBriefings.length}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Trilhas Criadas</dt>
                  <dd className="font-semibold text-[#F4F3FA]">
                    {learningPaths.length}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Em Andamento</dt>
                  <dd className="font-semibold text-[#F4F3FA]">
                    {activePaths.length}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Finalizadas</dt>
                  <dd className="font-semibold text-[#F4F3FA]">
                    {completedPaths.length}
                  </dd>
                </div>
              </dl>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">
                Projetos Ativos
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {activePaths.length === 0 ? (
                <p className="text-xs text-[#8D87AB]">
                  Seus projetos práticos ativos aparecerão aqui assim que você
                  aprovar uma proposta.
                </p>
              ) : (
                activePaths.slice(0, 3).map((path) => {
                  const pct = progressPercent(
                    path.completed_items,
                    path.total_items,
                  );
                  return (
                    <div
                      key={path.id}
                      className="space-y-2 rounded-xl border border-[#6A6292]/20 bg-[#100F1B] p-3.5"
                    >
                      <p className="text-xs font-semibold text-[#F4F3FA]">
                        {path.title}
                      </p>
                      <div className="flex items-center justify-between text-[11px] text-[#8D87AB]">
                        <span>
                          {path.completed_items} / {path.total_items} itens
                        </span>
                        <span className="font-medium text-[#D8D4FE]">{pct}%</span>
                      </div>
                      <Progress value={pct} className="h-1.5" />
                      <Button
                        asChild
                        size="sm"
                        variant="secondary"
                        className="mt-1 w-full"
                      >
                        <Link to={`/paths/${path.id}`}>
                          <span>Continuar Trilha</span>
                          <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </Button>
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
