import {
  ArrowRight,
  Compass,
  FileClock,
  Layers,
  Network,
  Plus,
  Search,
  Sparkles,
} from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useBriefings } from "@/features/briefings/hooks/useBriefings";
import { useLearningPaths } from "@/features/learning-paths/hooks/useLearningPaths";
import {
  formatShortDate,
  getPathStatusMeta,
  progressPercent,
} from "@/features/learning-paths/lib/path-helpers";
import type { Briefing, LearningPathSummary } from "@/lib/types";

type PathFilterTab = "ALL" | "ACTIVE" | "PLANNING" | "COMPLETED" | "ARCHIVED";

export function MyPathsPage() {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState<PathFilterTab>("ALL");
  const [searchTerm, setSearchTerm] = useState("");
  const [quickTopic, setQuickTopic] = useState("");

  const {
    data: paths = [],
    isLoading: isLoadingPaths,
    isError: isPathsError,
  } = useLearningPaths();
  const { data: briefings = [] } = useBriefings();

  const planningBriefings = useMemo(
    () => briefings.filter((b) => b.status === "PLANNING"),
    [briefings],
  );
  const activePaths = useMemo(
    () => paths.filter((p) => p.status === "ACTIVE"),
    [paths],
  );
  const completedPaths = useMemo(
    () => paths.filter((p) => p.status === "COMPLETED"),
    [paths],
  );
  const archivedPaths = useMemo(
    () => paths.filter((p) => p.status === "ARCHIVED"),
    [paths],
  );

  const normalizedQuery = searchTerm.trim().toLowerCase();

  const filteredPaths = useMemo<LearningPathSummary[]>(() => {
    if (activeTab === "PLANNING") return [];
    return paths.filter((path) => {
      if (activeTab === "ACTIVE" && path.status !== "ACTIVE") return false;
      if (activeTab === "COMPLETED" && path.status !== "COMPLETED") return false;
      if (activeTab === "ARCHIVED" && path.status !== "ARCHIVED") return false;
      if (!normalizedQuery) return true;
      return (
        path.title.toLowerCase().includes(normalizedQuery) ||
        path.project_specification.toLowerCase().includes(normalizedQuery)
      );
    });
  }, [activeTab, normalizedQuery, paths]);

  const filteredPlanning = useMemo<Briefing[]>(() => {
    if (activeTab !== "ALL" && activeTab !== "PLANNING") return [];
    return planningBriefings.filter((briefing) => {
      if (!normalizedQuery) return true;
      return (
        briefing.topic.toLowerCase().includes(normalizedQuery) ||
        briefing.practical_goal.toLowerCase().includes(normalizedQuery)
      );
    });
  }, [activeTab, normalizedQuery, planningBriefings]);

  const totalItems = paths.reduce((acc, p) => acc + p.total_items, 0);
  const totalCompleted = paths.reduce((acc, p) => acc + p.completed_items, 0);
  const overallPct = progressPercent(totalCompleted, totalItems);

  const handleQuickStart = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = quickTopic.trim();
    if (trimmed) {
      navigate(`/briefings/new?topic=${encodeURIComponent(trimmed)}`);
      return;
    }
    navigate("/briefings/new");
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Cabeçalho */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-4xl tracking-tight text-[#F4F3FA]">
            Minhas Trilhas
          </h1>
          <p className="mt-1.5 text-sm text-[#938DB2]">
            Acompanhe suas trilhas congeladas, retome seções desbloqueadas ou
            inicie um novo briefing estruturado.
          </p>
        </div>

        <Button asChild>
          <Link to="/briefings/new">
            <Plus className="h-4 w-4" />
            <span>Nova Trilha</span>
          </Link>
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Coluna Principal (8 cols) */}
        <div className="space-y-6 lg:col-span-8">
          {/* Barra rápida de criação (04-Courses.png) */}
          <Card className="border-[#5240E2]/40 bg-[#141226]">
            <CardContent className="p-4">
              <form
                onSubmit={handleQuickStart}
                className="flex flex-col gap-3 sm:flex-row sm:items-center"
              >
                <div className="relative flex-1">
                  <Sparkles className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8B7CFF]" />
                  <Input
                    value={quickTopic}
                    onChange={(e) => setQuickTopic(e.target.value)}
                    placeholder="O que você deseja construir e dominar a seguir?"
                    aria-label="Tema para nova trilha"
                    className="pl-9"
                  />
                </div>
                <Button type="submit" className="shrink-0">
                  <span>Estruturar Briefing</span>
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </form>
            </CardContent>
          </Card>

          {/* Foco Atual (trilhas ACTIVE) */}
          {activePaths.length > 0 && (
            <section aria-labelledby="current-focus-heading" className="space-y-3">
              <div className="flex items-center justify-between">
                <h2
                  id="current-focus-heading"
                  className="text-sm font-semibold text-[#D8D4FE]"
                >
                  Foco Atual
                </h2>
                <span className="text-xs text-[#8D87AB]">
                  {activePaths.length}{" "}
                  {activePaths.length === 1 ? "trilha ativa" : "trilhas ativas"}
                </span>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                {activePaths.slice(0, 2).map((path) => {
                  const statusMeta = getPathStatusMeta(path);
                  const pct = progressPercent(
                    path.completed_items,
                    path.total_items,
                  );

                  return (
                    <Card
                      key={path.id}
                      className="flex flex-col justify-between border-[#6A6292]/40 transition-colors hover:border-[#8B7CFF]/60"
                    >
                      <CardContent className="space-y-4 p-5">
                        <div className="flex items-start justify-between gap-2">
                          <Badge variant={statusMeta.variant}>
                            {statusMeta.label}
                          </Badge>
                          <span className="text-[11px] text-[#8D87AB]">
                            {path.unlocked_sections}/{path.total_sections} seções
                            liberadas
                          </span>
                        </div>

                        <div className="space-y-1.5">
                          <h3 className="line-clamp-2 text-base font-semibold text-[#F4F3FA]">
                            {path.title}
                          </h3>
                          <p className="line-clamp-2 text-xs leading-relaxed text-[#938DB2]">
                            {path.project_specification}
                          </p>
                        </div>

                        <div className="space-y-1.5">
                          <div className="flex items-center justify-between text-xs">
                            <span className="text-[#8D87AB]">
                              {path.completed_items}/{path.total_items} itens
                            </span>
                            <span className="font-semibold text-[#D8D4FE]">
                              {pct}%
                            </span>
                          </div>
                          <Progress value={pct} className="h-1.5" />
                        </div>

                        <Button asChild size="sm" className="w-full">
                          <Link to={`/paths/${path.id}`}>
                            <span>Continuar Estudo</span>
                            <ArrowRight className="h-3.5 w-3.5" />
                          </Link>
                        </Button>
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            </section>
          )}

          {/* Filtros + Busca + Catálogo */}
          <section aria-labelledby="catalog-heading" className="space-y-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <h2
                id="catalog-heading"
                className="text-sm font-semibold text-[#D8D4FE]"
              >
                Catálogo Completo
              </h2>
              <div className="relative w-full sm:w-64">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#7D779C]" />
                <Input
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Filtrar por título..."
                  aria-label="Filtrar trilhas por título"
                  className="h-9 pl-8 text-xs"
                />
              </div>
            </div>

            <Tabs
              value={activeTab}
              onValueChange={(value) => setActiveTab(value as PathFilterTab)}
            >
              <TabsList className="flex h-auto flex-wrap justify-start">
                <TabsTrigger value="ALL">
                  Todas ({paths.length + planningBriefings.length})
                </TabsTrigger>
                <TabsTrigger value="ACTIVE">
                  Em Andamento ({activePaths.length})
                </TabsTrigger>
                <TabsTrigger value="PLANNING">
                  Em Planejamento ({planningBriefings.length})
                </TabsTrigger>
                <TabsTrigger value="COMPLETED">
                  Finalizadas ({completedPaths.length})
                </TabsTrigger>
                <TabsTrigger value="ARCHIVED">
                  Arquivadas ({archivedPaths.length})
                </TabsTrigger>
              </TabsList>
            </Tabs>

            {isLoadingPaths ? (
              <Card>
                <CardContent className="py-10 text-center text-xs text-[#938DB2]">
                  Carregando suas trilhas...
                </CardContent>
              </Card>
            ) : isPathsError ? (
              <Card className="border-red-500/35">
                <CardContent className="py-8 text-center text-xs text-red-200">
                  Não foi possível carregar suas trilhas agora. Tente atualizar a
                  página.
                </CardContent>
              </Card>
            ) : filteredPaths.length === 0 && filteredPlanning.length === 0 ? (
              <Card>
                <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
                  <Compass className="h-8 w-8 text-[#6A6292]" />
                  <div>
                    <p className="text-sm font-medium text-[#D8D4FE]">
                      Nenhuma trilha encontrada neste filtro
                    </p>
                    <p className="mt-1 text-xs text-[#8D87AB]">
                      Ajuste o filtro ou estruture um novo briefing para iniciar
                      uma trilha personalizada.
                    </p>
                  </div>
                  <Button asChild size="sm" variant="secondary">
                    <Link to="/briefings/new">
                      <Plus className="h-3.5 w-3.5" />
                      <span>Criar Novo Briefing</span>
                    </Link>
                  </Button>
                </CardContent>
              </Card>
            ) : (
              <div className="space-y-3">
                {filteredPaths.map((path) => {
                  const statusMeta = getPathStatusMeta(path);
                  const pct = progressPercent(
                    path.completed_items,
                    path.total_items,
                  );

                  return (
                    <Card
                      key={path.id}
                      className="transition-colors hover:border-[#8B7CFF]/50"
                    >
                      <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
                        <div className="min-w-0 flex-1 space-y-1.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge variant={statusMeta.variant}>
                              {statusMeta.label}
                            </Badge>
                            <span className="text-[11px] text-[#7D779C]">
                              Atualizada em {formatShortDate(path.updated_at)}
                            </span>
                          </div>
                          <Link
                            to={`/paths/${path.id}`}
                            className="block truncate text-base font-semibold text-[#F4F3FA] hover:text-[#D8D4FE] hover:underline"
                          >
                            {path.title}
                          </Link>
                          <p className="line-clamp-2 text-xs text-[#938DB2]">
                            {path.project_specification}
                          </p>
                        </div>

                        <div className="flex shrink-0 flex-col items-stretch gap-2 sm:w-44 sm:items-end">
                          <div className="flex w-full items-center justify-between text-[11px] text-[#8D87AB]">
                            <span>
                              {path.completed_items}/{path.total_items} itens
                            </span>
                            <span className="font-semibold text-[#D8D4FE]">
                              {pct}%
                            </span>
                          </div>
                          <Progress value={pct} className="h-1.5 w-full" />
                          <Button
                            asChild
                            size="sm"
                            variant="secondary"
                            className="mt-1 w-full"
                          >
                            <Link to={`/paths/${path.id}`}>
                              <span>
                                {path.status === "ACTIVE"
                                  ? "Abrir Trilha"
                                  : "Consultar Trilha"}
                              </span>
                              <ArrowRight className="h-3.5 w-3.5" />
                            </Link>
                          </Button>
                        </div>
                      </CardContent>
                    </Card>
                  );
                })}

                {filteredPlanning.map((briefing) => (
                  <Card
                    key={briefing.id}
                    className="border-dashed border-[#6A6292]/40 bg-[#12111D]/90"
                  >
                    <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex items-center gap-2">
                          <Badge variant="progress">
                            <FileClock className="h-3 w-3" />
                            Em Planejamento
                          </Badge>
                          <span className="text-[11px] text-[#7D779C]">
                            Criado em {formatShortDate(briefing.created_at)}
                          </span>
                        </div>
                        <p className="truncate text-sm font-semibold text-[#F4F3FA]">
                          {briefing.topic}
                        </p>
                        <p className="line-clamp-1 text-xs text-[#938DB2]">
                          {briefing.practical_goal}
                        </p>
                      </div>
                      <Button asChild size="sm" variant="outline">
                        <Link to={`/briefings/${briefing.id}/proposals`}>
                          <span>Revisar Proposta</span>
                          <ArrowRight className="h-3.5 w-3.5" />
                        </Link>
                      </Button>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </section>
        </div>

        {/* Coluna Lateral Direita (4 cols) */}
        <div className="space-y-5 lg:col-span-4">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm font-semibold">
                <Layers className="h-4 w-4 text-[#8B7CFF]" />
                <span>Resumo da Jornada</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[#938DB2]">Conclusão Global</span>
                  <span className="font-semibold text-[#D8D4FE]">
                    {overallPct}%
                  </span>
                </div>
                <Progress value={overallPct} className="h-2" />
                <p className="text-[11px] text-[#7D779C]">
                  {totalCompleted} de {totalItems} itens concluídos no total
                </p>
              </div>

              <dl className="space-y-2 border-t border-[#6A6292]/20 pt-3 text-xs">
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Trilhas Ativas</dt>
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
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Arquivadas</dt>
                  <dd className="font-semibold text-[#F4F3FA]">
                    {archivedPaths.length}
                  </dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-[#938DB2]">Em Planejamento</dt>
                  <dd className="font-semibold text-[#F4F3FA]">
                    {planningBriefings.length}
                  </dd>
                </div>
              </dl>

              <Button asChild variant="outline" size="sm" className="w-full">
                <Link to="/performance">Ver Meu Desempenho</Link>
              </Button>
            </CardContent>
          </Card>

          {/* Preview honesto de v2 (Opção 1B) */}
          <Card className="border-[#6A6292]/30 bg-[#12111D]/90">
            <CardHeader className="flex flex-row items-center justify-between pb-2">
              <CardTitle className="flex items-center gap-2 text-sm font-semibold">
                <Network className="h-4 w-4 text-[#8B7CFF]" />
                <span>Árvore de Habilidades</span>
              </CardTitle>
              <Badge variant="soon">Em breve · v2</Badge>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-xs leading-relaxed text-[#8D87AB]">
                Visualização em grafo conectando competências consolidadas entre
                múltiplas trilhas e pré-requisitos sugeridos.
              </p>
              <div
                aria-hidden="true"
                className="flex h-28 items-center justify-center rounded-xl border border-dashed border-[#6A6292]/35 bg-[#0D0C16]/70 text-[11px] text-[#6D678B]"
              >
                Grafo interativo planejado para pós-MVP
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
