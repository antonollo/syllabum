import { AlertCircle, Archive, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ApiError } from "@/lib/api-client";

export interface ArchivePathDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  pathTitle: string;
  isSubmitting: boolean;
  error: unknown;
  onConfirmArchive: () => Promise<void>;
}

export function ArchivePathDialog({
  open,
  onOpenChange,
  pathTitle,
  isSubmitting,
  error,
  onConfirmArchive,
}: ArchivePathDialogProps) {
  const apiError =
    error instanceof ApiError
      ? error.message
      : error instanceof Error
        ? error.message
        : null;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-md">
        <DialogHeader>
          <div className="flex items-center gap-2">
            <Archive className="h-5 w-5 text-amber-300" />
            <DialogTitle className="font-display text-2xl font-normal">
              Arquivar trilha?
            </DialogTitle>
          </div>
          <DialogDescription>
            Você está prestes a arquivar{" "}
            <strong className="text-[#F4F3FA]">{pathTitle}</strong>. A trilha
            permanecerá disponível para consulta e poderá ser derivada via Fork,
            mas o registro de progresso, notas e entregas será bloqueado em modo
            somente leitura.
          </DialogDescription>
        </DialogHeader>

        {apiError && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-red-500/40 bg-red-500/12 px-3 py-2 text-xs text-red-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
            <span>{apiError}</span>
          </div>
        )}

        <DialogFooter className="pt-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={isSubmitting}
          >
            Cancelar
          </Button>
          <Button
            type="button"
            variant="destructive"
            onClick={() => void onConfirmArchive()}
            disabled={isSubmitting}
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Arquivando...</span>
              </>
            ) : (
              <>
                <Archive className="h-4 w-4" />
                <span>Confirmar Arquivamento</span>
              </>
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
