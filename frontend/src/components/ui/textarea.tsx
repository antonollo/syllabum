import type { Ref, TextareaHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export interface TextareaProps
  extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  ref?: Ref<HTMLTextAreaElement>;
}

export function Textarea({ className, ref, ...props }: TextareaProps) {
  return (
    <textarea
      ref={ref}
      className={cn(
        "flex min-h-[88px] w-full rounded-lg border border-[#6A6292]/35 bg-[#0E0D17]/85 px-3.5 py-2.5 text-sm text-[#F4F3FA] placeholder:text-[#5B5578] transition-colors focus-visible:outline-none focus-visible:border-[#8B7CFF] focus-visible:ring-2 focus-visible:ring-[#5240E2]/35 disabled:cursor-not-allowed disabled:opacity-50",
        className,
      )}
      {...props}
    />
  );
}
