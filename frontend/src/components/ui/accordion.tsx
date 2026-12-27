import * as AccordionPrimitive from "@radix-ui/react-accordion";
import { ChevronDown } from "lucide-react";
import type { ComponentPropsWithoutRef, Ref } from "react";
import { cn } from "@/lib/utils";

export const Accordion = AccordionPrimitive.Root;

export function AccordionItem({
  className,
  ref,
  ...props
}: ComponentPropsWithoutRef<typeof AccordionPrimitive.Item> & {
  ref?: Ref<HTMLDivElement>;
}) {
  return (
    <AccordionPrimitive.Item
      ref={ref}
      className={cn(
        "rounded-xl border border-[#6A6292]/25 bg-[#100F1B]/80 transition-colors data-[state=open]:border-[#8B7CFF]/45",
        className,
      )}
      {...props}
    />
  );
}

export function AccordionTrigger({
  className,
  children,
  ref,
  ...props
}: ComponentPropsWithoutRef<typeof AccordionPrimitive.Trigger> & {
  ref?: Ref<HTMLButtonElement>;
}) {
  return (
    <AccordionPrimitive.Header className="flex">
      <AccordionPrimitive.Trigger
        ref={ref}
        className={cn(
          "flex flex-1 items-center justify-between gap-4 px-4 py-3.5 text-left text-sm font-medium text-[#F4F3FA] transition-colors hover:text-[#D8D4FE] cursor-pointer [&[data-state=open]>svg]:rotate-180",
          className,
        )}
        {...props}
      >
        {children}
        <ChevronDown className="h-4 w-4 shrink-0 text-[#8D87AB] transition-transform duration-200" />
      </AccordionPrimitive.Trigger>
    </AccordionPrimitive.Header>
  );
}

export function AccordionContent({
  className,
  children,
  ref,
  ...props
}: ComponentPropsWithoutRef<typeof AccordionPrimitive.Content> & {
  ref?: Ref<HTMLDivElement>;
}) {
  return (
    <AccordionPrimitive.Content
      ref={ref}
      className="overflow-hidden text-sm"
      {...props}
    >
      <div className={cn("border-t border-[#6A6292]/20 px-4 pb-4 pt-3", className)}>
        {children}
      </div>
    </AccordionPrimitive.Content>
  );
}
