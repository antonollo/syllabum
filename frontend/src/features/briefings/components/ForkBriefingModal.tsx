import { AlertCircle, ArrowRight, GitFork, Loader2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/lib/api-client";
import type { Briefing, ForkBriefingRequest, ProjectScale } from "@/lib/types";
import { cn } from "@/lib/utils";

export interface ForkBriefingModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  sourceBriefing: Briefing;
  isSubmitting: boolean;
  error: unknown;
  onConfirmFork: (overrides: ForkBriefingRequest) => Promise<void>;
}

const SCALES: Array<{ value: ProjectScale; label: string }> = [
  { value: "SMALL", label: "Focado / Curto" },
  { value: "MEDIUM", label: "Aplicação MVP" },
  { value: "LARGE", label: "Aprofundado" },
];

export function ForkBriefingModal({
  open,
  onOpenChange,
  sourceBriefing,
  isSubmitting,
  error,
  onConfirmFork,
}: ForkBriefingModalProps) {
  const [topic, setTopic] = useState(sourceBriefing.topic);
  const [practicalGoal, setPracticalGoal] = useState(
    sourceBriefing.practical_goal,
  );
  const [stackContext, setStackContext] = useState(sourceBriefing.stack_context);
  const [projectScale, setProjectScale] = useState<ProjectScale>(
    sourceBriefing.project_scale,
  );

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const overrides: ForkBriefingRequest = {};
    if (topic.trim() && topic.trim() !== sourceBriefing.topic) {
      overrides.topic = topic.trim();
    }
    if (
      practicalGoal.trim() &&
      practicalGoal.trim() !== sourceBriefing.practical_goal
    ) {
      overrides.practical_goal = practicalGoal.trim();
    }
    if (
      stackContext.trim() &&
      stackContext.trim() !== sourceBriefing.stack_context
    ) {
      overrides.stack_context = stackContext.trim();
    }
    if (projectScale !== sourceBriefing.project_scale) {
      overrides.project_scale = projectScale;
    }
    await onConfirmFork(overrides);
  };

  const apiError =
    error instanceof ApiError
      ? error.message
      : error instanceof Error
        ? error.message
        : null;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <div className="flex items-center gap-2">
            <GitFork className="h-5 w-5 text-[#8B7CFF]" />
            <DialogTitle className="font-display text-2xl font-normal">
              Derivar Briefing (Fork)
            </DialogTitle>
          </div>
          <DialogDescription>
            Cria um novo briefing independente vinculado a este original, sem
            alterar a proposta ou trilha anterior. Ajuste o que desejar abaixo:
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4">
          {apiError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-500/40 bg-red-500/12 px-3 py-2 text-xs text-red-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <span>{apiError}</span>
            </div>
          )}

          <div className="space-y-1.5">
            <Label htmlFor="fork-topic">Tema</Label>
            <Input
              id="fork-topic"
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="fork-goal">Objetivo prático</Label>
            <Textarea
              id="fork-goal"
              rows={2}
              value={practicalGoal}
              onChange={(e) => setPracticalGoal(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="fork-stack">Stack e ambiente</Label>
            <Input
              id="fork-stack"
              value={stackContext}
              onChange={(e) => setStackContext(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <Label>Escala do projeto</Label>
            <div className="grid grid-cols-3 gap-2">
              {SCALES.map((scale) => (
                <button
                  key={scale.value}
                  type="button"
                  onClick={() => setProjectScale(scale.value)}
                  className={cn(
                    "rounded-lg border px-3 py-2 text-xs font-medium transition-colors cursor-pointer",
                    projectScale === scale.value
                      ? "border-[#8B7CFF] bg-[#5240E2]/25 text-[#D8D4FE]"
                      : "border-[#6A6292]/30 bg-[#100F1B] text-[#938DB2] hover:border-[#6A6292]/60",
                  )}
                >
                  {scale.label}
                </button>
              ))}
            </div>
          </div>

          <DialogFooter className="pt-1">
            <Button
              type="button"
              variant="outline"
              onClick={() => onOpenChange(false)}
              disabled={isSubmitting}
            >
              Cancelar
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Criando Fork...</span>
                </>
              ) : (
                <>
                  <span>Criar Fork e Gerar v1</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
