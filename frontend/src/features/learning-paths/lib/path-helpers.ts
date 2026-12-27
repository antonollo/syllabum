import type {
  ItemProgressStatus,
  ItemResource,
  ItemType,
  LearningPathDetail,
  LearningPathStatus,
  PathSection,
  SectionItem,
} from "@/lib/types";

export function formatShortDate(iso: string): string {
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

export function progressPercent(completed: number, total: number): number {
  if (total <= 0) return 0;
  return Math.round((completed / total) * 100);
}

export function isPathMutable(status: LearningPathStatus): boolean {
  return status === "ACTIVE";
}

export function getPathStatusMeta(path: {
  status: LearningPathStatus;
  completed_items: number;
}): {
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

export function getItemTypeMeta(type: ItemType): {
  label: string;
  shortLabel: string;
  chipClass: string;
} {
  switch (type) {
    case "STUDY":
      return {
        label: "Estudo Guiado",
        shortLabel: "STUDY",
        chipClass: "border-[#8B7CFF]/45 bg-[#5240E2]/20 text-[#D8D4FE]",
      };
    case "ACTIVITY":
      return {
        label: "Atividade Prática",
        shortLabel: "ACTIVITY",
        chipClass: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
      };
    case "MILESTONE":
      return {
        label: "Marco do Projeto",
        shortLabel: "MILESTONE",
        chipClass: "border-amber-500/45 bg-amber-500/15 text-amber-300",
      };
  }
}

export function getItemProgressMeta(status: ItemProgressStatus): {
  label: string;
  badgeVariant: "outline" | "progress" | "new";
} {
  switch (status) {
    case "TODO":
      return { label: "A fazer", badgeVariant: "outline" };
    case "IN_PROGRESS":
      return { label: "Em progresso", badgeVariant: "progress" };
    case "DONE":
      return { label: "Concluído", badgeVariant: "new" };
  }
}

export interface FlattenedSectionItem {
  section: PathSection;
  item: SectionItem;
}

export function flattenUnlockedItems(
  path: LearningPathDetail,
): FlattenedSectionItem[] {
  const result: FlattenedSectionItem[] = [];
  for (const section of path.sections) {
    if (section.lock_status !== "UNLOCKED") continue;
    for (const item of section.items) {
      result.push({ section, item });
    }
  }
  return result;
}

export function findRecommendedNextItem(
  path: LearningPathDetail,
): FlattenedSectionItem | null {
  const unlocked = flattenUnlockedItems(path);
  if (unlocked.length === 0) return null;
  const firstInProgress = unlocked.find(
    (entry) => entry.item.progress.status === "IN_PROGRESS",
  );
  if (firstInProgress) return firstInProgress;
  const firstTodo = unlocked.find(
    (entry) => entry.item.progress.status !== "DONE",
  );
  return firstTodo ?? unlocked[0];
}

export interface AggregatedPathResource extends ItemResource {
  sectionTitle: string;
  itemTitle: string;
  itemId: string;
}

export function collectUnlockedResources(
  path: LearningPathDetail,
): AggregatedPathResource[] {
  const resources: AggregatedPathResource[] = [];
  for (const section of path.sections) {
    if (section.lock_status !== "UNLOCKED") continue;
    for (const item of section.items) {
      for (const resource of item.resources) {
        resources.push({
          ...resource,
          sectionTitle: section.title,
          itemTitle: item.title,
          itemId: item.id,
        });
      }
    }
  }
  return resources;
}

export function collectUnlockedMilestones(
  path: LearningPathDetail,
): FlattenedSectionItem[] {
  return flattenUnlockedItems(path).filter(
    (entry) => entry.item.item_type === "MILESTONE",
  );
}
