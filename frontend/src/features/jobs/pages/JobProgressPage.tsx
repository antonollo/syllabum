import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Circle,
  Loader2,
  Sparkles,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { useBriefing } from "@/features/briefings/hooks/useBriefings";
import { useJobPolling } from "@/features/jobs/hooks/useJobPolling";
import { getTrackedJobById } from "@/features/jobs/lib/active-jobs-store";
import type { JobRun, JobType, ProjectScale } from "@/lib/types";
import { cn } from "@/lib/utils";

const SCALE_LABELS: Record<ProjectScale, string> = {
  SMALL: "Focado / Curto (~2 seções)",
  MEDIUM: "Aplicação MVP (~3 seções)",
  LARGE: "Aprofundado / Produção (~4 seções)",
};

function getJobHeading(jobType?: JobType): { title: string; subtitle: string } {
  switch (jobType) {
    case "FEEDBACK_REVISION":
      return {
        title: "Revisando Proposta",
        subtitle:
          "Processando seu feedback e roteando a melhor estratégia de atualização",
      };
    case "SYNTHESIZE_PATH":
      return {
        title: "Sintetizando Trilha Congelada",
        subtitle:
          "Construindo pontes conceituais, recursos curados e checkpoints práticos",
      };
    case "INITIAL_PROPOSAL":
    default:
      return {
        title: "Gerando Proposta v1",
        subtitle:
          "Acompanhando o pipeline de estruturação da sua trilha em tempo real",
      };
  }
}

function getPipelineStages(jobType?: JobType): string[] {
  switch (jobType) {
    case "FEEDBACK_REVISION":
      return [
        "Feedback validado e enfileirado (QUEUED)",
        "Classificando rota de revisão (LOCAL / TARGETED / DEEP_RESEARCH)",
        "Atualizando seções, itens planejados e fontes mapeadas",
        "Consolidando nova versão revisável da proposta",
      ];
    case "SYNTHESIZE_PATH":
      return [
        "Proposta aprovada e enfileirada para síntese (QUEUED)",
        "Carregando escopo congelado e fontes mapeadas",
        "Sintetizando seções e itens Contextual Bridge (STUDY, ACTIVITY, MILESTONE)",
        "Gravando snapshot imutável da trilha no PostgreSQL",
      ];
    case "INITIAL_PROPOSAL":
    default:
      return [
        "Briefing validado e enfileirado (QUEUED)",
        "Analisando conhecimento prévio e objetivo prático",
        "Mapeando fontes abertas e referências curadas",
        "Estruturando projeto prático, seções e exclusões explícitas",
        "Consolidando Proposta v1 revisável",
      ];
  }
}

function computeStageState(
  job: JobRun | undefined,
  stages: string[],
): { activeIndex: number; progressPercent: number } {
  if (!job || job.status === "QUEUED") {
    return { activeIndex: 0, progressPercent: 18 };
  }
  if (job.status === "SUCCEEDED") {
    return { activeIndex: stages.length, progressPercent: 100 };
  }
  if (job.status === "FAILED") {
    return { activeIndex: Math.min(2, stages.length - 1), progressPercent: 60 };
  }

  const stepLower = (job.current_step ?? "").toLowerCase();
  let index = 1;
  if (
    stepLower.includes("mapeando") ||
    stepLower.includes("targeted") ||
    stepLower.includes("deep_research") ||
    stepLower.includes("local") ||
    stepLower.includes("sintetizando")
  ) {
    index = Math.min(2, stages.length - 1);
  }
  if (
    stepLower.includes("estruturando") ||
    stepLower.includes("validando") ||
    stepLower.includes("finalizando")
  ) {
    index = Math.max(stages.length - 2, 1);
  }

  const progressPercent = Math.min(
    92,
    Math.round(((index + 0.65) / stages.length) * 100),
  );
  return { activeIndex: index, progressPercent };
}

export function JobProgressPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const tracked = useMemo(
    () => (jobId ? getTrackedJobById(jobId) : null),
    [jobId],
  );

  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const resolveDestination = useCallback(
    (completedJob: JobRun): string => {
      if (completedJob.job_type === "SYNTHESIZE_PATH" && completedJob.result_id) {
        return `/paths/${completedJob.result_id}`;
      }
      const resolvedBriefingId =
        searchParams.get("briefingId") ??
        tracked?.briefingId ??
        (completedJob.target_type === "BRIEFING"
          ? completedJob.target_id
          : undefined);
      if (resolvedBriefingId) {
        return `/briefings/${resolvedBriefingId}/proposals`;
      }
      return "/planning";
    },
    [searchParams, tracked?.briefingId],
  );

  const handleSucceeded = useCallback(
    (completedJob: JobRun) => {
      const targetUrl = resolveDestination(completedJob);
      navigate(targetUrl, { replace: true });
    },
    [navigate, resolveDestination],
  );

  const { job, isActive, isSucceeded, isFailed, error } = useJobPolling(jobId, {
    onSucceeded: handleSucceeded,
  });

  const briefingId =
    searchParams.get("briefingId") ??
    tracked?.briefingId ??
    (job?.target_type === "BRIEFING" ? job.target_id : undefined);

  const { data: briefing } = useBriefing(briefingId);

  useEffect(() => {
    if (!isActive) return;
    const timer = window.setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [isActive]);

  const heading = getJobHeading(job?.job_type ?? tracked?.jobType);
  const stages = getPipelineStages(job?.job_type ?? tracked?.jobType);
  const { activeIndex, progressPercent } = computeStageState(job, stages);
  const stackChips = (briefing?.stack_context ?? "")
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Breadcrumb + Etapa */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs text-[#8D87AB]">
          <Link to="/paths" className="hover:text-[#D8D4FE]">
            Minhas Trilhas
          </Link>
          <span>/</span>
          <Link to="/planning" className="hover:text-[#D8D4FE]">
            Em Planejamento
          </Link>
          <span>/</span>
          <span className="text-[#D8D4FE]">Processando</span>
        </div>

        <Badge variant="default" className="rounded-full px-3 py-1">
          Etapa 2 de 2 · Processamento
        </Badge>
      </div>

      {/* Cabeçalho */}
      <div>
        <h1 className="font-display text-3xl tracking-tight text-[#F4F3FA] sm:text-4xl">
          {heading.title}
        </h1>
        <p className="mt-1.5 text-sm text-[#938DB2]">{heading.subtitle}</p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Coluna principal: Pipeline de execução */}
        <Card className="lg:col-span-8">
          <CardHeader className="space-y-4 pb-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#6A6292]/40 bg-[#1B1830] px-3 py-1 text-[11px] font-semibold uppercase tracking-wider">
                {isFailed ? (
                  <>
                    <AlertTriangle className="h-3.5 w-3.5 text-red-400" />
                    <span className="text-red-300">FAILED · ERRO</span>
                  </>
                ) : isSucceeded ? (
                  <>
                    <CheckCircle2 className="h-3.5 w-3.5 text-[#4ADE80]" />
                    <span className="text-[#4ADE80]">SUCCEEDED · CONCLUÍDO</span>
                  </>
                ) : (
                  <>
                    <span className="h-2 w-2 animate-pulse rounded-full bg-[#8B7CFF]" />
                    <span className="text-[#D8D4FE]">
                      {job?.status === "RUNNING"
                        ? "RUNNING · EM ANDAMENTO"
                        : "QUEUED · NA FILA"}
                    </span>
                  </>
                )}
              </div>

              <span className="text-xs font-medium text-[#8D87AB]">
                202 Accepted · {elapsedSeconds}s
              </span>
            </div>

            <Progress
              value={progressPercent}
              indicatorClassName={
                isFailed
                  ? "bg-red-500"
                  : isSucceeded
                    ? "bg-[#00A63E]"
                    : undefined
              }
            />
          </CardHeader>

          <CardContent className="space-y-3">
            {/* Etapa atual reportada pelo Worker ARQ */}
            {job?.current_step && !isFailed && (
              <div className="rounded-xl border border-[#8B7CFF]/45 bg-[#1B1830]/90 px-4 py-3">
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5 text-sm font-medium text-[#D8D4FE]">
                    {isSucceeded ? (
                      <CheckCircle2 className="h-4 w-4 text-[#4ADE80]" />
                    ) : (
                      <Loader2 className="h-4 w-4 animate-spin text-[#8B7CFF]" />
                    )}
                    <span>{job.current_step}</span>
                  </div>
                  <Badge variant={isSucceeded ? "new" : "default"}>
                    {isSucceeded ? "Finalizado" : "Etapa atual"}
                  </Badge>
                </div>
              </div>
            )}

            {/* Lista de estágios do pipeline */}
            <ol className="space-y-2.5">
              {stages.map((label, idx) => {
                const isCompleted = isSucceeded || idx < activeIndex;
                const isCurrent = !isSucceeded && !isFailed && idx === activeIndex;
                return (
                  <li
                    key={label}
                    className={cn(
                      "flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-xs transition-colors sm:text-sm",
                      isCurrent
                        ? "border-[#8B7CFF]/55 bg-[#1A172E] text-[#F4F3FA]"
                        : isCompleted
                          ? "border-[#6A6292]/25 bg-[#11101C] text-[#D8D4FE]"
                          : "border-[#6A6292]/15 bg-[#0F0E18] text-[#736D94]",
                    )}
                  >
                    <span className="flex items-center gap-3">
                      {isCompleted ? (
                        <CheckCircle2 className="h-4 w-4 shrink-0 text-[#4ADE80]" />
                      ) : isCurrent ? (
                        <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[#8B7CFF]" />
                      ) : (
                        <Circle className="h-4 w-4 shrink-0 text-[#4C476B]" />
                      )}
                      <span>{label}</span>
                    </span>
                    <span className="shrink-0 text-[11px] font-medium">
                      {isCompleted
                        ? "Concluído"
                        : isCurrent
                          ? "Em andamento"
                          : "Pendente"}
                    </span>
                  </li>
                );
              })}
            </ol>

            {/* Erro de job FAILED ou erro de rede */}
            {(isFailed || error) && (
              <div
                role="alert"
                className="mt-4 space-y-3 rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-200"
              >
                <div className="flex items-start gap-2.5">
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
                  <div>
                    <p className="font-semibold">
                      Não foi possível concluir o processamento
                    </p>
                    <p className="mt-1 text-xs text-red-200/85">
                      {job?.error_message ??
                        (error instanceof Error
                          ? error.message
                          : "Erro inesperado ao consultar o status do job.")}
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button asChild size="sm" variant="secondary">
                    <Link
                      to={
                        briefingId
                          ? `/briefings/${briefingId}/proposals`
                          : "/planning"
                      }
                    >
                      Voltar ao planejamento
                    </Link>
                  </Button>
                </div>
              </div>
            )}

            {/* Ação manual caso concluído */}
            {isSucceeded && job && (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#00A63E]/40 bg-[#00A63E]/10 px-4 py-3">
                <span className="text-xs font-medium text-[#86EFAC]">
                  Processamento finalizado! Redirecionando para o resultado...
                </span>
                <Button asChild size="sm">
                  <Link to={resolveDestination(job)}>
                    <span>Abrir resultado</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </Button>
              </div>
            )}

            {/* Rodapé informativo */}
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#6A6292]/20 pt-4">
              <p className="max-w-md text-xs text-[#8D87AB]">
                Você pode sair desta página com segurança. A geração continua em
                segundo plano em <span className="text-[#D8D4FE]">Em Planejamento</span>.
              </p>
              <Button asChild variant="outline" size="sm">
                <Link to="/planning">Ir para Em Planejamento</Link>
              </Button>
            </div>
          </CardContent>
        </Card>

        {/* Coluna lateral: Briefing enviado + Próximo passo */}
        <div className="space-y-5 lg:col-span-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between gap-2 pb-3">
              <CardTitle className="text-sm font-semibold">
                Briefing Enviado
              </CardTitle>
              <Badge variant="outline" className="text-[10px]">
                Somente leitura
              </Badge>
            </CardHeader>
            <CardContent className="space-y-3 text-xs text-[#B6B0D2]">
              {briefing ? (
                <>
                  <div>
                    <span className="font-semibold text-[#F4F3FA]">Tema: </span>
                    <span>{briefing.topic}</span>
                  </div>
                  <div>
                    <span className="font-semibold text-[#F4F3FA]">
                      Objetivo:{" "}
                    </span>
                    <span>{briefing.practical_goal}</span>
                  </div>
                  <div>
                    <span className="font-semibold text-[#F4F3FA]">
                      Base prévia:{" "}
                    </span>
                    <span>{briefing.prior_knowledge}</span>
                  </div>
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
                  <div>
                    <span className="font-semibold text-[#F4F3FA]">Escala: </span>
                    <span>{SCALE_LABELS[briefing.project_scale]}</span>
                  </div>
                </>
              ) : (
                <p className="text-[#7D779C]">
                  Carregando parâmetros do briefing associado ao job...
                </p>
              )}
            </CardContent>
          </Card>

          <Card className="border-[#5240E2]/35 bg-[#151326]">
            <CardHeader className="pb-2">
              <CardTitle className="flex items-center gap-2 text-sm text-[#D8D4FE]">
                <Sparkles className="h-4 w-4 text-[#8B7CFF]" />
                <span>Próximo Passo</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="text-xs leading-relaxed text-[#A39DC0]">
              {job?.job_type === "SYNTHESIZE_PATH"
                ? "Assim que a síntese concluir, sua trilha congelada será aberta com a Seção 1 desbloqueada pronta para execução."
                : "Assim que a geração concluir, você será levado para revisar a ementa, enviar feedback se quiser e aprovar antes de congelar a trilha."}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
