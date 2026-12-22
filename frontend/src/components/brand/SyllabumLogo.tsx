import { cn } from "@/lib/utils";

export interface SyllabumLogoProps {
  compact?: boolean;
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function SyllabumLogo({
  compact = false,
  size = "md",
  className,
}: SyllabumLogoProps) {
  const iconSize =
    size === "sm" ? "h-7 w-7" : size === "lg" ? "h-10 w-10" : "h-8 w-8";
  const textSize =
    size === "sm" ? "text-xl" : size === "lg" ? "text-[26px]" : "text-2xl";

  return (
    <div className={cn("inline-flex items-center gap-2.5 select-none", className)}>
      <img
        src="/logo-mark.png"
        alt="Syllabum"
        width={36}
        height={36}
        className={cn(iconSize, "shrink-0 object-contain drop-shadow-[0_0_12px_rgba(139,124,255,0.45)]")}
      />
      {!compact && (
        <span
          className={cn(
            "font-display tracking-tight text-[#D8D4FE] leading-none",
            textSize,
          )}
        >
          Syllabum
        </span>
      )}
    </div>
  );
}
