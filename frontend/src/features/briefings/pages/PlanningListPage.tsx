import {
  ArrowRight,
  Clock,
  FileCheck2,
  FileClock,
  GitFork,
  Loader2,
  Plus,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useBriefings } from "@/features/briefings/hooks/useBriefings";
import { getActiveJobForBriefing } from "@/features/jobs/lib/active-jobs-store";
import type { ProjectScale } from "@/lib/types";

const SCALE_TAG: Record<ProjectScale, string> = {
  SMALL: "Curto",
  MEDIUM: "MVP",
  LARGE: "Produção",
};

function formatDate(iso: string): string {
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

export function PlanningListPage() {
  const { data: briefings = [], isPending } = useBriefings();
  const [filter, setFilter] = useState<"PLANNING" | "APPROVED" | "ALL">(
    "PLANNING",
  );

  const planningCount = briefings.filter((b) => b.status === "PLANNING").length;
  const approvedCount = briefings.filter((b) => b.status === "APPROVED").length;

  const filtered = briefings.filter((briefing) => {
    if (filter === "ALL") return true;
    return briefing.status === filter;
  });

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl tracking-tight text-[#F4F3FA] sm:text-4xl">
            Em Planejamento
          </h1>
          <p className="mt-1.5 text-sm text-[#938DB2]">
            Revise propostas versionadas, envie ajustes ou aprove briefings para
            sintetizar trilhas congeladas
          </p>
        </div>

        <Button asChild>
          <Link to="/briefings/new">
            <Plus className="h-4 w-4" />
            <span>Novo Briefing</span>
          </Link>
        </Button>
      </div>

      <Tabs
        value={filter}
        onValueChange={(value) =>
          setFilter(value as "PLANNING" | "APPROVED" | "ALL")
        }
      >
        <TabsList>
          <TabsTrigger value="PLANNING">
            Em Planejamento ({planningCount})
          </TabsTrigger>
          <TabsTrigger value="APPROVED">Aprovados ({approvedCount})</TabsTrigger>
          <TabsTrigger value="ALL">Todos ({briefings.length})</TabsTrigger>
        </TabsList>
      </Tabs>

      {isPending ? (
        <div className="flex min-h-[30vh] items-center justify-center gap-2 text-xs text-[#938DB2]">
          <Loader2 className="h-5 w-5 animate-spin text-[#8B7CFF]" />
          <span>Carregando briefings...</span>
        </div>
      ) : filtered.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center justify-center gap-3 py-12 text-center">
            <FileClock className="h-8 w-8 text-[#6A6292]" />
            <div>
              <p className="text-sm font-semibold text-[#F4F3FA]">
                Nenhum briefing nesta aba
              </p>
              <p className="mt-1 text-xs text-[#8D87AB]">
                Estruture um novo briefing para gerar sua primeira proposta
                revisável.
              </p>
            </div>
            <Button asChild size="sm" className="mt-2">
              <Link to="/briefings/new">
                <Plus className="h-4 w-4" />
                <span>Criar Briefing</span>
              </Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {filtered.map((briefing) => {
            const activeJob = getActiveJobForBriefing(briefing.id);
            const isPlanning = briefing.status === "PLANNING";
            return (
              <Card
                key={briefing.id}
                className="transition-colors hover:border-[#8B7CFF]/55"
              >
                <CardContent className="flex h-full flex-col justify-between gap-4 p-5">
                  <div className="space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge variant={isPlanning ? "progress" : "completed"}>
                          {isPlanning ? (
                            <>
                              <FileClock className="h-3 w-3" />
                              Em Planejamento
                            </>
                          ) : (
                            <>
                              <FileCheck2 className="h-3 w-3" />
                              Aprovado
                            </>
                          )}
                        </Badge>
                        <Badge variant="outline">
                          {SCALE_TAG[briefing.project_scale]}
                        </Badge>
                        {briefing.parent_briefing_id && (
                          <Badge variant="secondary">
                            <GitFork className="h-3 w-3" />
                            Fork
                          </Badge>
                        )}
                      </div>

                      <span className="inline-flex items-center gap-1 text-[11px] text-[#7D779C]">
                        <Clock className="h-3 w-3" />
                        {formatDate(briefing.updated_at)}
                      </span>
                    </div>

                    <h2 className="text-base font-semibold text-[#F4F3FA]">
                      {briefing.topic}
                    </h2>
                    <p className="line-clamp-2 text-xs leading-relaxed text-[#938DB2]">
                      {briefing.practical_goal}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[#6A6292]/20 pt-3">
                    <span className="truncate text-[11px] text-[#7D779C]">
                      {briefing.stack_context}
                    </span>

                    <div className="flex items-center gap-2">
                      {activeJob && (
                        <Button asChild size="sm" variant="secondary">
                          <Link
                            to={`/jobs/${activeJob.jobId}?briefingId=${encodeURIComponent(briefing.id)}`}
                          >
                            Ver Job
                          </Link>
                        </Button>
                      )}
                      <Button asChild size="sm">
                        <Link to={`/briefings/${briefing.id}/proposals`}>
                          <span>
                            {isPlanning ? "Revisar Proposta" : "Ver Ementa"}
                          </span>
                          <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
