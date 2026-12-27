import { zodResolver } from "@hookform/resolvers/zod";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Check,
  ChevronDown,
  ChevronUp,
  FolderKanban,
  Layers,
  Loader2,
  Plus,
  ShieldOff,
  X,
} from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import { useForm, useWatch } from "react-hook-form";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { z } from "zod";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useCreateBriefingMutation } from "@/features/briefings/hooks/useBriefings";
import { ApiError } from "@/lib/api-client";
import type { ProjectScale } from "@/lib/types";
import { cn } from "@/lib/utils";

const briefingSchema = z.object({
  topic: z
    .string()
    .trim()
    .min(2, "Informe o tema central que deseja estudar.")
    .max(200, "O tema pode ter no máximo 200 caracteres."),
  practical_goal: z
    .string()
    .trim()
    .min(5, "Descreva o objetivo prático que o projeto deve cumprir."),
  prior_knowledge: z
    .string()
    .trim()
    .min(3, "Informe seu conhecimento prévio para calibrarmos as exclusões."),
  stack_context: z
    .string()
    .trim()
    .min(2, "Adicione pelo menos uma tecnologia ou ferramenta da sua stack."),
  project_scale: z.enum(["SMALL", "MEDIUM", "LARGE"]),
  additional_notes: z.string().optional(),
});

type BriefingFormValues = z.infer<typeof briefingSchema>;

const KNOWLEDGE_PRESETS = [
  {
    id: "new",
    label: "Novo no tema",
    template:
      "Tenho base geral de programação, mas estou começando do zero neste tema específico.",
  },
  {
    id: "intermediate",
    label: "Intermediário",
    template:
      "Já conheço os fundamentos e sintaxe básica. Quero focar em arquitetura prática, testes e casos reais.",
  },
  {
    id: "other-stack",
    label: "Domino outra stack",
    template:
      "Já tenho experiência profissional em outra linguagem/framework e quero pular introduções básicas.",
  },
] as const;

const SCALE_OPTIONS: Array<{
  value: ProjectScale;
  title: string;
  sectionsHint: string;
  description: string;
}> = [
  {
    value: "SMALL",
    title: "Focado / Curto",
    sectionsHint: "~2 seções",
    description:
      "Prova de conceito enxuta para destravar um conceito específico.",
  },
  {
    value: "MEDIUM",
    title: "Aplicação MVP",
    sectionsHint: "~3 seções",
    description: "Projeto funcional ponta a ponta com arquitetura limpa.",
  },
  {
    value: "LARGE",
    title: "Aprofundado / Produção",
    sectionsHint: "~4 seções",
    description:
      "Sistema robusto com testes, observabilidade e trade-offs avançados.",
  },
];

const QUICK_STACK_SUGGESTIONS = [
  "Python 3.12",
  "FastAPI",
  "PostgreSQL",
  "Redis",
  "Docker",
  "TypeScript",
  "React",
];

export function CreateBriefingPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialTopic = searchParams.get("topic") ?? "";
  const createMutation = useCreateBriefingMutation();

  const [selectedPreset, setSelectedPreset] = useState<string>("intermediate");
  const [stackInput, setStackInput] = useState("");
  const [stackTags, setStackTags] = useState<string[]>([
    "Python 3.12",
    "PostgreSQL",
    "Docker",
  ]);
  const [showNotes, setShowNotes] = useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    control,
    formState: { errors },
  } = useForm<BriefingFormValues>({
    resolver: zodResolver(briefingSchema),
    defaultValues: {
      topic: initialTopic,
      practical_goal: "",
      prior_knowledge: "",
      stack_context: "Python 3.12, PostgreSQL, Docker",
      project_scale: "MEDIUM",
      additional_notes: "",
    },
  });

  const watched = useWatch({ control });

  const syncStackTags = (nextTags: string[]) => {
    setStackTags(nextTags);
    setValue("stack_context", nextTags.join(", "), { shouldValidate: true });
  };

  const addStackTag = (raw: string) => {
    const cleaned = raw.trim();
    if (!cleaned) return;
    if (stackTags.some((t) => t.toLowerCase() === cleaned.toLowerCase())) {
      setStackInput("");
      return;
    }
    syncStackTags([...stackTags, cleaned]);
    setStackInput("");
  };

  const removeStackTag = (tag: string) => {
    syncStackTags(stackTags.filter((item) => item !== tag));
  };

  const handleStackKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      addStackTag(stackInput);
    }
  };

  const applyKnowledgePreset = (presetId: string, template: string) => {
    setSelectedPreset(presetId);
    if (!watched.prior_knowledge?.trim()) {
      setValue("prior_knowledge", template, { shouldValidate: true });
    }
  };

  const onSubmit = async (values: BriefingFormValues) => {
    try {
      const response = await createMutation.mutateAsync({
        topic: values.topic,
        practical_goal: values.practical_goal,
        prior_knowledge: values.prior_knowledge,
        stack_context: values.stack_context,
        project_scale: values.project_scale,
        additional_notes: values.additional_notes?.trim() || null,
      });
      navigate(
        `/jobs/${response.job.id}?briefingId=${encodeURIComponent(response.briefing.id)}`,
      );
    } catch {
      // Erro exibido via `createMutation.error`
    }
  };

  const apiError =
    createMutation.error instanceof ApiError
      ? createMutation.error.message
      : createMutation.error instanceof Error
        ? createMutation.error.message
        : null;

  const isReadyToGenerate =
    Boolean(watched.topic?.trim()) &&
    Boolean(watched.practical_goal?.trim()) &&
    Boolean(watched.prior_knowledge?.trim()) &&
    Boolean(watched.stack_context?.trim());

  const activeScaleMeta =
    SCALE_OPTIONS.find((item) => item.value === watched.project_scale) ??
    SCALE_OPTIONS[1];

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Breadcrumb + Etapa */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs text-[#8D87AB]">
          <Link to="/paths" className="hover:text-[#D8D4FE]">
            Minhas Trilhas
          </Link>
          <span>/</span>
          <span className="text-[#D8D4FE]">Novo Briefing</span>
        </div>
        <Badge variant="default" className="rounded-full px-3 py-1">
          Etapa 1 de 2 · Briefing
        </Badge>
      </div>

      {/* Título principal */}
      <div>
        <h1 className="font-display text-3xl tracking-tight text-[#F4F3FA] sm:text-4xl">
          Novo Briefing
        </h1>
        <p className="mt-1.5 text-sm text-[#938DB2]">
          Estruture os parâmetros da trilha para gerar uma Proposta v1 revisável
        </p>
      </div>

      {apiError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-red-500/40 bg-red-500/12 px-4 py-3 text-xs text-red-200"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
          <span>{apiError}</span>
        </div>
      )}

      <form
        onSubmit={handleSubmit(onSubmit)}
        noValidate
        className="grid grid-cols-1 gap-6 lg:grid-cols-12"
      >
        {/* Coluna esquerda: Formulário estruturado em 3 blocos (08-CreateBriefing) */}
        <div className="space-y-5 lg:col-span-8">
          {/* Bloco 1: Alvo da Trilha */}
          <Card>
            <CardHeader className="pb-4">
              <CardTitle className="text-base text-[#F4F3FA]">
                1. Alvo da Trilha
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-1.5">
                <Label htmlFor="briefing-topic">
                  Tema de estudo <span className="text-[#8B7CFF]">*</span>
                </Label>
                <Input
                  id="briefing-topic"
                  placeholder="Ex.: FastAPI assíncrono com SQLAlchemy 2.0, Redis e ARQ"
                  aria-invalid={Boolean(errors.topic)}
                  {...register("topic")}
                />
                <p className="text-[11px] text-[#6E688E]">
                  Defina o tema central ou tecnologia que deseja dominar.
                </p>
                {errors.topic && (
                  <p className="text-xs text-red-300">{errors.topic.message}</p>
                )}
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="briefing-goal">
                  Objetivo prático específico{" "}
                  <span className="text-[#8B7CFF]">*</span>
                </Label>
                <Textarea
                  id="briefing-goal"
                  rows={3}
                  placeholder="Ex.: Construir o backend de uma aplicação multi-usuário com filas assíncronas e autenticação via cookie HttpOnly."
                  aria-invalid={Boolean(errors.practical_goal)}
                  {...register("practical_goal")}
                />
                <p className="text-[11px] text-[#6E688E]">
                  Descreva o que o projeto prático fio-condutor deve ser capaz de
                  fazer.
                </p>
                {errors.practical_goal && (
                  <p className="text-xs text-red-300">
                    {errors.practical_goal.message}
                  </p>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Bloco 2: Ponto de Partida & Contexto */}
          <Card>
            <CardHeader className="pb-4">
              <CardTitle className="text-base text-[#F4F3FA]">
                2. Ponto de Partida & Contexto
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="briefing-prior-knowledge">
                  Conhecimento prévio <span className="text-[#8B7CFF]">*</span>
                </Label>

                <div className="flex flex-wrap gap-2">
                  {KNOWLEDGE_PRESETS.map((preset) => {
                    const active = selectedPreset === preset.id;
                    return (
                      <button
                        key={preset.id}
                        type="button"
                        onClick={() =>
                          applyKnowledgePreset(preset.id, preset.template)
                        }
                        className={cn(
                          "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer",
                          active
                            ? "border-[#8B7CFF]/70 bg-[#5240E2]/25 text-[#D8D4FE]"
                            : "border-[#6A6292]/30 bg-[#100F1B] text-[#938DB2] hover:border-[#6A6292]/60 hover:text-[#F4F3FA]",
                        )}
                      >
                        {active && <Check className="h-3 w-3" />}
                        <span>{preset.label}</span>
                      </button>
                    );
                  })}
                </div>

                <Textarea
                  id="briefing-prior-knowledge"
                  rows={3}
                  placeholder="Ex.: Já domino Python, FastAPI síncrono e SQL básico. Quero focar em concorrência, sessões async e filas em background."
                  aria-invalid={Boolean(errors.prior_knowledge)}
                  {...register("prior_knowledge")}
                />
                <p className="text-[11px] text-[#6E688E]">
                  Usado para gerar exclusões explícitas (o que deixar de fora da
                  trilha para evitar repetição).
                </p>
                {errors.prior_knowledge && (
                  <p className="text-xs text-red-300">
                    {errors.prior_knowledge.message}
                  </p>
                )}
              </div>

              <div className="space-y-2">
                <Label htmlFor="briefing-stack-input">
                  Stack e ambiente <span className="text-[#8B7CFF]">*</span>
                </Label>
                <input type="hidden" {...register("stack_context")} />

                <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#6A6292]/35 bg-[#0E0D17]/85 p-2">
                  {stackTags.map((tag) => (
                    <span
                      key={tag}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[#6A6292]/40 bg-[#1B192C] px-2.5 py-1 text-xs font-medium text-[#D8D4FE]"
                    >
                      <span>{tag}</span>
                      <button
                        type="button"
                        aria-label={`Remover ${tag}`}
                        onClick={() => removeStackTag(tag)}
                        className="text-[#8D87AB] hover:text-white cursor-pointer"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}

                  <div className="flex min-w-[160px] flex-1 items-center gap-1.5">
                    <input
                      id="briefing-stack-input"
                      type="text"
                      value={stackInput}
                      onChange={(e) => setStackInput(e.target.value)}
                      onKeyDown={handleStackKeyDown}
                      placeholder="+ Adicionar tecnologia e pressionar Enter..."
                      className="w-full bg-transparent px-1.5 py-1 text-xs text-[#F4F3FA] placeholder:text-[#5B5578] focus:outline-none"
                    />
                    {stackInput.trim() && (
                      <Button
                        type="button"
                        size="sm"
                        variant="secondary"
                        onClick={() => addStackTag(stackInput)}
                        className="h-7 px-2 text-[11px]"
                      >
                        <Plus className="h-3 w-3" />
                        Adicionar
                      </Button>
                    )}
                  </div>
                </div>

                {/* Sugestões rápidas */}
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] text-[#6E688E]">Sugestões:</span>
                  {QUICK_STACK_SUGGESTIONS.filter(
                    (item) => !stackTags.includes(item),
                  ).map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      onClick={() => addStackTag(suggestion)}
                      className="rounded-md border border-[#6A6292]/25 bg-[#121120] px-2 py-0.5 text-[11px] text-[#938DB2] transition-colors hover:border-[#8B7CFF]/50 hover:text-[#D8D4FE] cursor-pointer"
                    >
                      + {suggestion}
                    </button>
                  ))}
                </div>

                {errors.stack_context && (
                  <p className="text-xs text-red-300">
                    {errors.stack_context.message}
                  </p>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Bloco 3: Escala do Projeto Prático */}
          <Card>
            <CardHeader className="pb-4">
              <CardTitle className="text-base text-[#F4F3FA]">
                3. Escala do Projeto Prático{" "}
                <span className="text-[#8B7CFF]">*</span>
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div
                role="radiogroup"
                aria-label="Escala do Projeto Prático"
                className="grid grid-cols-1 gap-3 sm:grid-cols-3"
              >
                {SCALE_OPTIONS.map((option) => {
                  const selected = watched.project_scale === option.value;
                  return (
                    <button
                      key={option.value}
                      type="button"
                      role="radio"
                      aria-checked={selected}
                      onClick={() =>
                        setValue("project_scale", option.value, {
                          shouldValidate: true,
                        })
                      }
                      className={cn(
                        "flex flex-col items-start rounded-xl border p-4 text-left transition-all cursor-pointer",
                        selected
                          ? "border-[#8B7CFF] bg-[#5240E2]/18 shadow-[0_0_24px_-10px_rgba(139,124,255,0.65)]"
                          : "border-[#6A6292]/30 bg-[#100F1B] hover:border-[#6A6292]/60",
                      )}
                    >
                      <div className="flex w-full items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-[#F4F3FA]">
                          {option.title}
                        </span>
                        <span
                          className={cn(
                            "h-4 w-4 rounded-full border-2",
                            selected
                              ? "border-[#8B7CFF] bg-[#8B7CFF] shadow-[inset_0_0_0_3px_#14131E]"
                              : "border-[#6A6292]/50",
                          )}
                        />
                      </div>
                      <span className="mt-0.5 text-[11px] font-medium text-[#8B7CFF]">
                        {option.sectionsHint}
                      </span>
                      <p className="mt-2 text-xs leading-relaxed text-[#938DB2]">
                        {option.description}
                      </p>
                    </button>
                  );
                })}
              </div>

              {/* Observações opcionais expansíveis */}
              <div className="border-t border-[#6A6292]/20 pt-3">
                <button
                  type="button"
                  onClick={() => setShowNotes((prev) => !prev)}
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-[#9E97BE] transition-colors hover:text-[#D8D4FE] cursor-pointer"
                >
                  {showNotes ? (
                    <ChevronUp className="h-3.5 w-3.5" />
                  ) : (
                    <ChevronDown className="h-3.5 w-3.5" />
                  )}
                  <span>
                    Observações ou recursos que você já possui (opcional)
                  </span>
                </button>

                {showNotes && (
                  <div className="mt-3 space-y-1.5">
                    <Label htmlFor="briefing-notes">Notas adicionais</Label>
                    <Textarea
                      id="briefing-notes"
                      rows={3}
                      placeholder="Ex.: Já tenho o curso X na Udemy e prefiro focar nos capítulos práticos; uso Windows com WSL2."
                      {...register("additional_notes")}
                    />
                  </div>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Ações do rodapé */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <Button asChild type="button" variant="outline">
              <Link to="/planning">Cancelar</Link>
            </Button>

            <Button
              type="submit"
              size="lg"
              disabled={createMutation.isPending}
            >
              {createMutation.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Enfileirando Proposta v1...</span>
                </>
              ) : (
                <>
                  <span>Gerar Proposta v1</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </Button>
          </div>
        </div>

        {/* Coluna direita: Resumo ao vivo + Entregáveis da Proposta v1 */}
        <div className="space-y-5 lg:col-span-4">
          <Card className="sticky top-6">
            <CardHeader className="flex flex-row items-center justify-between gap-2 pb-3">
              <CardTitle className="text-sm font-semibold">
                Resumo do Briefing
              </CardTitle>
              <Badge variant={isReadyToGenerate ? "new" : "outline"}>
                {isReadyToGenerate ? "Pronto para gerar" : "Em preenchimento"}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs text-[#A39DC0]">
              <p className="flex items-start gap-2">
                <Check
                  className={cn(
                    "mt-0.5 h-3.5 w-3.5 shrink-0",
                    watched.topic?.trim()
                      ? "text-[#8B7CFF]"
                      : "text-[#423D5C]",
                  )}
                />
                <span>
                  <strong className="text-[#F4F3FA]">Tema: </strong>
                  {watched.topic?.trim() || "Ainda não informado"}
                </span>
              </p>
              <p className="flex items-start gap-2">
                <Check
                  className={cn(
                    "mt-0.5 h-3.5 w-3.5 shrink-0",
                    watched.practical_goal?.trim()
                      ? "text-[#8B7CFF]"
                      : "text-[#423D5C]",
                  )}
                />
                <span>
                  <strong className="text-[#F4F3FA]">Objetivo: </strong>
                  {watched.practical_goal?.trim() || "Ainda não informado"}
                </span>
              </p>
              <p className="flex items-start gap-2">
                <Check
                  className={cn(
                    "mt-0.5 h-3.5 w-3.5 shrink-0",
                    watched.prior_knowledge?.trim()
                      ? "text-[#8B7CFF]"
                      : "text-[#423D5C]",
                  )}
                />
                <span>
                  <strong className="text-[#F4F3FA]">Base prévia: </strong>
                  {watched.prior_knowledge?.trim() || "Ainda não informada"}
                </span>
              </p>
              <p className="flex items-start gap-2">
                <Check
                  className={cn(
                    "mt-0.5 h-3.5 w-3.5 shrink-0",
                    stackTags.length > 0 ? "text-[#8B7CFF]" : "text-[#423D5C]",
                  )}
                />
                <span>
                  <strong className="text-[#F4F3FA]">Stack: </strong>
                  {stackTags.length > 0 ? stackTags.join(", ") : "Nenhuma"}
                </span>
              </p>
              <p className="flex items-start gap-2">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#8B7CFF]" />
                <span>
                  <strong className="text-[#F4F3FA]">Escala: </strong>
                  {activeScaleMeta.title} ({activeScaleMeta.sectionsHint})
                </span>
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-3">
              <CardTitle className="text-sm font-semibold">
                O que será gerado na Proposta v1
              </CardTitle>
              <p className="text-[11px] text-[#7D779C]">
                Entregáveis da primeira ementa revisável
              </p>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="flex items-start gap-2.5">
                <FolderKanban className="mt-0.5 h-4 w-4 shrink-0 text-[#8B7CFF]" />
                <div>
                  <p className="font-medium text-[#F4F3FA]">Projeto prático</p>
                  <p className="text-[#8D87AB]">
                    Escopo detalhado e entregas do projeto fio-condutor.
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5">
                <Layers className="mt-0.5 h-4 w-4 shrink-0 text-[#8B7CFF]" />
                <div>
                  <p className="font-medium text-[#F4F3FA]">Seções ordenadas</p>
                  <p className="text-[#8D87AB]">
                    Sequência planejada em Estudo, Atividade e Milestones.
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5">
                <BookOpen className="mt-0.5 h-4 w-4 shrink-0 text-[#8B7CFF]" />
                <div>
                  <p className="font-medium text-[#F4F3FA]">Fontes curadas</p>
                  <p className="text-[#8D87AB]">
                    Documentações abertas e referências curadas mapeadas.
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5">
                <ShieldOff className="mt-0.5 h-4 w-4 shrink-0 text-[#8B7CFF]" />
                <div>
                  <p className="font-medium text-[#F4F3FA]">
                    Exclusões explícitas
                  </p>
                  <p className="text-[#8D87AB]">
                    Tópicos deixados fora do escopo de propósito.
                  </p>
                </div>
              </div>

              <div className="rounded-lg border border-[#5240E2]/35 bg-[#5240E2]/10 p-3 text-[11px] leading-relaxed text-[#D8D4FE]">
                Você poderá revisar, enviar feedback para gerar novas versões e
                aprovar a ementa antes de a trilha ser sintetizada e congelada.
              </div>
            </CardContent>
          </Card>
        </div>
      </form>
    </div>
  );
}
