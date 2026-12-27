import { AlertCircle, ArrowRight, Info, Loader2, Sparkles } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ApiError } from "@/lib/api-client";

const QUICK_ADJUSTMENT_CHIPS = [
  {
    label: "+ Incluir Docker Compose",
    text: "Incluir configuração de Docker Compose para subir os serviços juntos.",
    hint: "TARGETED",
  },
  {
    label: "- Simplificar projeto prático",
    text: "Simplificar o projeto prático mantendo apenas o fluxo principal.",
    hint: "LOCAL",
  },
  {
    label: "+ Focar mais em testes",
    text: "Adicionar mais foco prático em testes automatizados e casos de borda.",
    hint: "TARGETED",
  },
  {
    label: "↻ Trocar foco (Deep Research)",
    text: "Mudar o foco arquitetural e substituir as fontes mapeadas por outra abordagem.",
    hint: "DEEP_RESEARCH",
  },
] as const;

export interface AdjustProposalModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  versionNumber: number;
  isSubmitting: boolean;
  error: unknown;
  onSubmitFeedback: (feedback: string) => Promise<void>;
}

export function AdjustProposalModal({
  open,
  onOpenChange,
  versionNumber,
  isSubmitting,
  error,
  onSubmitFeedback,
}: AdjustProposalModalProps) {
  const [feedback, setFeedback] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);

  const appendChip = (snippet: string) => {
    setValidationError(null);
    setFeedback((prev) => {
      const trimmed = prev.trim();
      if (!trimmed) return snippet;
      if (trimmed.includes(snippet)) return prev;
      return `${trimmed}\n${snippet}`;
    });
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const cleaned = feedback.trim();
    if (!cleaned) {
      setValidationError("Descreva o ajuste desejado antes de gerar a nova versão.");
      return;
    }
    setValidationError(null);
    await onSubmitFeedback(cleaned);
    setFeedback("");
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
          <div className="flex items-center gap-2.5">
            <Sparkles className="h-5 w-5 text-[#8B7CFF]" />
            <DialogTitle className="font-display text-2xl font-normal text-[#F4F3FA]">
              Ajustar Proposta v{versionNumber}
            </DialogTitle>
            <Badge variant="default" className="text-[10px]">
              Refinar Escopo
            </Badge>
          </div>
          <DialogDescription>
            Descreva o que você deseja modificar, acrescentar ou remover na
            ementa, projeto prático ou exclusões antes de congelar a trilha.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-4">
          {(validationError || apiError) && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-lg border border-red-500/40 bg-red-500/12 px-3 py-2 text-xs text-red-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <span>{validationError ?? apiError}</span>
            </div>
          )}

          <div className="space-y-1.5">
            <Label htmlFor="proposal-feedback-input">
              O que você deseja ajustar? <span className="text-[#8B7CFF]">*</span>
            </Label>
            <Textarea
              id="proposal-feedback-input"
              rows={4}
              value={feedback}
              onChange={(e) => {
                setFeedback(e.target.value);
                if (validationError) setValidationError(null);
              }}
              placeholder="Ex.: Incluir uma seção de Docker Compose para subir Redis e Postgres juntos, ou simplificar os tópicos introdutórios."
            />
          </div>

          <div className="space-y-2">
            <p className="text-xs font-medium text-[#D8D4FE]">
              Sugestões de Ajustes Rápidos
            </p>
            <div className="flex flex-wrap gap-2">
              {QUICK_ADJUSTMENT_CHIPS.map((chip) => (
                <button
                  key={chip.label}
                  type="button"
                  onClick={() => appendChip(chip.text)}
                  className="rounded-lg border border-[#6A6292]/35 bg-[#100F1B] px-2.5 py-1.5 text-xs text-[#C4BEE0] transition-colors hover:border-[#8B7CFF]/60 hover:bg-[#1B1830] hover:text-white cursor-pointer"
                >
                  {chip.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-start gap-2.5 rounded-xl border border-[#5240E2]/35 bg-[#5240E2]/10 px-3.5 py-3 text-xs text-[#C4BEE0]">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#8B7CFF]" />
            <span>
              A versão <strong className="text-[#F4F3FA]">v{versionNumber}</strong>{" "}
              será arquivada no histórico como <strong className="text-[#F4F3FA]">REJECTED</strong>{" "}
              e uma nova <strong className="text-[#D8D4FE]">Proposta v{versionNumber + 1}</strong>{" "}
              será gerada em segundo plano pela rota mais adequada (LOCAL, TARGETED ou DEEP_RESEARCH).
            </span>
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
                  <span>Enfileirando v{versionNumber + 1}...</span>
                </>
              ) : (
                <>
                  <span>Gerar Proposta v{versionNumber + 1}</span>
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
