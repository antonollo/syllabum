import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type { ButtonHTMLAttributes, Ref } from "react";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#8B7CFF]/70 focus-visible:ring-offset-2 focus-visible:ring-offset-[#0C0B13] disabled:pointer-events-none disabled:opacity-50 cursor-pointer",
  {
    variants: {
      variant: {
        default:
          "bg-gradient-to-r from-[#5240E2] to-[#6B58F3] text-white shadow-[0_8px_24px_-6px_rgba(82,64,226,0.55)] hover:from-[#5D4CEB] hover:to-[#7967FA] active:scale-[0.99]",
        secondary:
          "bg-[#1B192A] text-[#D8D4FE] border border-[#6A6292]/35 hover:bg-[#232038] hover:border-[#8B7CFF]/55",
        outline:
          "border border-[#6A6292]/40 bg-[#14131E]/70 text-[#E7E5F5] hover:bg-[#1E1C2E] hover:border-[#8B7CFF]/60",
        ghost:
          "text-[#A9A3C7] hover:bg-[#1B192A] hover:text-[#F4F3FA]",
        destructive:
          "bg-red-500/15 text-red-300 border border-red-500/35 hover:bg-red-500/25",
        link: "text-[#8B7CFF] underline-offset-4 hover:underline p-0 h-auto",
      },
      size: {
        default: "h-10 px-4 py-2",
        sm: "h-8 rounded-md px-3 text-xs",
        lg: "h-11 rounded-lg px-6 text-sm font-semibold",
        icon: "h-9 w-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

export interface ButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
  ref?: Ref<HTMLButtonElement>;
}

export function Button({
  className,
  variant,
  size,
  asChild = false,
  ref,
  ...props
}: ButtonProps) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp
      ref={ref}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  );
}
