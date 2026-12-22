import { cva, type VariantProps } from "class-variance-authority";
import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium tracking-wide transition-colors",
  {
    variants: {
      variant: {
        default: "border-[#5240E2]/50 bg-[#5240E2]/20 text-[#D8D4FE]",
        secondary: "border-[#6A6292]/35 bg-[#1B192A] text-[#C4BEE0]",
        outline: "border-[#6A6292]/40 bg-transparent text-[#B4AED1]",
        new: "border-[#00A63E]/45 bg-[#00A63E]/15 text-[#4ADE80]",
        progress: "border-[#A6A300]/50 bg-[#A6A300]/15 text-[#EAB308]",
        completed: "border-[#5240E2]/55 bg-[#5240E2]/20 text-[#D8D4FE]",
        archived: "border-[#636363]/50 bg-[#636363]/20 text-[#A3A3A3]",
        soon: "border-[#8B7CFF]/35 bg-[#8B7CFF]/12 text-[#B8AEFF]",
        destructive: "border-red-500/40 bg-red-500/15 text-red-300",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface BadgeProps
  extends HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}
