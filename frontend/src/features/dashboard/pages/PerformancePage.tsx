import {
  ArrowRight,
  Award,
  CheckCircle2,
  Clock,
  Compass,
  Flame,
  Network,
  TrendingUp,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useBriefings } from "@/features/briefings/hooks/useBriefings";
import { useLearningPaths } from "@/features/learning-paths/hooks/useLearningPaths";
import {
  formatShortDate,
  getPathStatusMeta,
  progressPercent,
} from "@/features/learning-paths/lib/path-helpers";

export function PerformancePage() {
  const { data: paths = [], isLoading } = useLearningPaths();
  const { data: briefings = [] } = useBriefings();

  const totalItems = paths.reduce((acc, p) => acc + p.total_items, 0);
  const completedItems = paths.reduce((acc, p) => acc + p.completed_items, 0);
  const overallRate = progressPercent(completedItems, totalItems);

  const activeCount = paths.filter((p) => p.status === "ACTIVE").length;
  const completedCount = paths.filter((p) => p.status === "COMPLETED").length;
  const archivedCount = paths.filter((p) => p.status === "ARCHIVED").length;
  const planningCount = briefings.filter((b) => b.status === "PLANNING").length;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl tracking-tight text-[#F4F3FA]">
            Meu Desempenho
          </h1>
          <p className="mt-1.5 text-sm text-[#938DB2]">
            Indicadores reais calculados diretamente a partir das suas trilhas
            congeladas e itens concluídos.
          </p>
        </div>

        <Button asChild variant="outline">
          <Link to="/paths">
            <span>Explorar Minhas Trilhas</span>
            <ArrowRight className="h-4 w-4" />
          </Link>
        </Button>
      </div>

      {/* KPIs reais derivados da API */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="space-y-2 p-5">
            <div className="flex items-center justify-between text-xs text-[#938DB2]">
              <span>Itens Concluídos</span>
              <CheckCircle2 className="h-4 w-4 text-[#4ADE80]" />
            </div>
            <p className="font-display text-3xl text-[#F4F3FA]">
              {completedItems}
              <span className="ml-1 font-sans text-sm font-normal text-[#7D779C]">
                / {totalItems}
              </span>
            </p>
            <p className="text-[11px] text-[#8D87AB]">
              Soma real entre todas as trilhas sintetizadas
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-2 p-5">
            <div className="flex items-center justify-between text-xs text-[#938DB2]">
              <span>Taxa de Conclusão</span>
              <TrendingUp className="h-4 w-4 text-[#8B7CFF]" />
            </div>
            <p className="font-display text-3xl text-[#F4F3FA]">
              {overallRate}%
            </p>
            <Progress value={overallRate} className="h-1.5" />
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-2 p-5">
            <div className="flex items-center justify-between text-xs text-[#938DB2]">
              <span>Trilhas Finalizadas</span>
              <Award className="h-4 w-4 text-[#D8D4FE]" />
            </div>
            <p className="font-display text-3xl text-[#F4F3FA]">
              {completedCount}
            </p>
            <p className="text-[11px] text-[#8D87AB]">
              {activeCount} ativa(s) · {archivedCount} arquivada(s)
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="space-y-2 p-5">
            <div className="flex items-center justify-between text-xs text-[#938DB2]">
              <span>Briefings no Pipeline</span>
              <Compass className="h-4 w-4 text-[#EAB308]" />
            </div>
            <p className="font-display text-3xl text-[#F4F3FA]">
              {briefings.length}
            </p>
            <p className="text-[11px] text-[#8D87AB]">
              {planningCount} em planejamento ·{" "}
              {briefings.length - planningCount} aprovado(s)
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Progresso real por trilha (8 cols) */}
        <Card className="lg:col-span-8">
          <CardHeader className="pb-3">
            <CardTitle className="text-base font-semibold">
              Progresso por Trilha
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {isLoading ? (
              <p className="py-6 text-center text-xs text-[#938DB2]">
                Carregando métricas...
              </p>
            ) : paths.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#6A6292]/35 px-6 py-8 text-center">
                <p className="text-sm font-medium text-[#D8D4FE]">
                  Nenhuma trilha sintetizada ainda
                </p>
                <p className="mt-1 text-xs text-[#8D87AB]">
                  Aprove uma proposta de briefing para começar a acompanhar seu
                  progresso por seção e marco prático.
                </p>
              </div>
            ) : (
              paths.map((path) => {
                const badge = getPathStatusMeta(path);
                const pct = progressPercent(
                  path.completed_items,
                  path.total_items,
                );
                return (
                  <div
                    key={path.id}
                    className="space-y-2 rounded-xl border border-[#6A6292]/25 bg-[#100F1B] p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <Link
                        to={`/paths/${path.id}`}
                        className="text-sm font-semibold text-[#F4F3FA] hover:text-[#D8D4FE] hover:underline"
                      >
                        {path.title}
                      </Link>
                      <Badge variant={badge.variant}>{badge.label}</Badge>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#8D87AB]">
                      <span>
                        {path.unlocked_sections}/{path.total_sections} seções
                        desbloqueadas · {path.completed_items}/
                        {path.total_items} itens
                      </span>
                      <span className="font-semibold text-[#D8D4FE]">
                        {pct}%
                      </span>
                    </div>

                    <Progress value={pct} className="h-1.5" />

                    <p className="text-[10px] text-[#6D678B]">
                      Última atualização: {formatShortDate(path.updated_at)}
                    </p>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>

        {/* Previews honestos pós-MVP (4 cols — Opção 1B) */}
        <div className="space-y-5 lg:col-span-4">
          <Card className="border-[#6A6292]/30 bg-[#12111D]/90">
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="flex items-center gap-2 text-sm font-semibold">
                <Flame className="h-4 w-4 text-[#8B7CFF]" />
                <span>Ofensiva & Horas</span>
              </CardTitle>
              <Badge variant="soon">Em breve · v2</Badge>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex items-center gap-3 rounded-xl border border-dashed border-[#6A6292]/30 bg-[#0D0C16]/70 p-3.5">
                <Clock className="h-5 w-5 shrink-0 text-[#6A6292]" />
                <p className="text-xs leading-relaxed text-[#8D87AB]">
                  Registro de sessões de foco, ofensiva diária (streak) e mapa
                  de calor semanal serão habilitados na v2 sem uso de dados
                  estimados.
                </p>
              </div>
            </CardContent>
          </Card>

          <Card className="border-[#6A6292]/30 bg-[#12111D]/90">
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="flex items-center gap-2 text-sm font-semibold">
                <Network className="h-4 w-4 text-[#8B7CFF]" />
                <span>Árvore de Habilidades</span>
              </CardTitle>
              <Badge variant="soon">Em breve · v2</Badge>
            </CardHeader>
            <CardContent className="space-y-2">
              <p className="text-xs leading-relaxed text-[#8D87AB]">
                Consolidação automática das competências técnicas demonstradas
                nos seus marcos práticos entregues.
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
