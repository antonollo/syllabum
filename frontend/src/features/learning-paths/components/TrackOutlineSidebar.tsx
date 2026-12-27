import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Circle,
  CircleDot,
  Flag,
  Lock,
  Wrench,
} from "lucide-react";
import { Link } from "react-router-dom";
import { Progress } from "@/components/ui/progress";
import { progressPercent } from "@/features/learning-paths/lib/path-helpers";
import type { ItemType, LearningPathDetail } from "@/lib/types";
import { cn } from "@/lib/utils";

export interface TrackOutlineSidebarProps {
  path: LearningPathDetail;
  activeItemId: string;
}

function ItemTypeIcon({ type }: { type: ItemType }) {
  if (type === "STUDY") return <BookOpen className="h-3.5 w-3.5 shrink-0" />;
  if (type === "ACTIVITY") return <Wrench className="h-3.5 w-3.5 shrink-0" />;
  return <Flag className="h-3.5 w-3.5 shrink-0" />;
}

export function TrackOutlineSidebar({
  path,
  activeItemId,
}: TrackOutlineSidebarProps) {
  const pct = progressPercent(path.completed_items, path.total_items);

  return (
    <aside
      aria-label="Conteúdo da trilha"
      className="flex w-full shrink-0 flex-col border-b border-[#6A6292]/25 bg-[#11101C]/90 lg:w-[288px] lg:border-b-0 lg:border-r"
    >
      {/* Cabeçalho do outline */}
      <div className="space-y-3 border-b border-[#6A6292]/20 p-4">
        <Link
          to={`/paths/${path.id}`}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#9D97BC] transition-colors hover:text-[#D8D4FE]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Voltar para a Trilha</span>
        </Link>

        <div>
          <p className="text-[10px] font-semibold uppercase tracking-wider text-[#8B7CFF]">
            Conteúdo da Trilha
          </p>
          <h2 className="mt-1 line-clamp-2 text-sm font-semibold text-[#F4F3FA]">
            {path.title}
          </h2>
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-[11px] text-[#8D87AB]">
            <span>
              {path.completed_items}/{path.total_items} itens concluídos
            </span>
            <span className="font-semibold text-[#D8D4FE]">{pct}%</span>
          </div>
          <Progress value={pct} className="h-1.5" />
        </div>
      </div>

      {/* Lista de seções UNLOCKED e LOCKED */}
      <nav className="flex-1 space-y-4 overflow-y-auto p-3">
        {path.sections.map((section) => {
          const isLocked = section.lock_status === "LOCKED";
          const isSectionDone =
            section.total_items > 0 &&
            section.completed_items === section.total_items;

          return (
            <div key={section.id} className="space-y-1.5">
              <div
                className={cn(
                  "flex items-start justify-between gap-2 rounded-lg px-2.5 py-2",
                  isLocked
                    ? "border border-[#6A6292]/15 bg-[#0D0C16]/80 text-[#6F698D]"
                    : "bg-[#171527]/80 text-[#D8D4FE]",
                )}
              >
                <div className="min-w-0">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-[#8D87AB]">
                    Seção {section.order_index}
                  </p>
                  <p className="truncate text-xs font-semibold">
                    {section.title}
                  </p>
                </div>
                {isLocked ? (
                  <Lock
                    className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#6F698D]"
                    aria-label="Seção bloqueada"
                  />
                ) : (
                  <span
                    className={cn(
                      "shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold",
                      isSectionDone
                        ? "bg-[#00A63E]/20 text-[#4ADE80]"
                        : "bg-[#5240E2]/20 text-[#D8D4FE]",
                    )}
                  >
                    {section.completed_items}/{section.total_items}
                  </span>
                )}
              </div>

              {isLocked ? (
                <p className="px-2.5 text-[11px] leading-relaxed text-[#676182]">
                  Bloqueada ({section.total_items} itens) — conclua 100% da
                  seção anterior para desbloquear.
                </p>
              ) : (
                <ul className="space-y-1 pl-1">
                  {section.items.map((item) => {
                    const isActive = item.id === activeItemId;
                    const status = item.progress.status;

                    return (
                      <li key={item.id}>
                        <Link
                          to={`/paths/${path.id}/items/${item.id}`}
                          aria-current={isActive ? "page" : undefined}
                          className={cn(
                            "flex items-start gap-2.5 rounded-xl border px-2.5 py-2 text-xs transition-colors",
                            isActive
                              ? "border-[#8B7CFF]/60 bg-[#5240E2]/20 text-[#F4F3FA]"
                              : "border-transparent text-[#A9A3C7] hover:bg-[#19172B] hover:text-[#F4F3FA]",
                          )}
                        >
                          <span className="mt-0.5 shrink-0">
                            {status === "DONE" ? (
                              <CheckCircle2 className="h-3.5 w-3.5 text-[#4ADE80]" />
                            ) : status === "IN_PROGRESS" ? (
                              <CircleDot className="h-3.5 w-3.5 text-[#EAB308]" />
                            ) : (
                              <Circle className="h-3.5 w-3.5 text-[#5D577A]" />
                            )}
                          </span>
                          <div className="min-w-0 flex-1">
                            <p className="line-clamp-2 font-medium leading-snug">
                              {item.title}
                            </p>
                            <p className="mt-1 inline-flex items-center gap-1 text-[10px] text-[#7D779C]">
                              <ItemTypeIcon type={item.item_type} />
                              <span>{item.item_type}</span>
                            </p>
                          </div>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          );
        })}
      </nav>
    </aside>
  );
}
