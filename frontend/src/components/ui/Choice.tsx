import type { ButtonHTMLAttributes } from "react";
import { cn } from "../../lib/utils";

type ChoiceProps = ButtonHTMLAttributes<HTMLButtonElement> & { active: boolean };

/** One option in a small group: a radio, a tab or a toggle, depending on its role. */
export function Choice({ active, role, className, ...props }: ChoiceProps) {
  const state = role === "radio" ? { "aria-checked": active } : role === "tab" ? { "aria-selected": active } : { "aria-pressed": active };
  return (
    <button
      type="button"
      role={role}
      {...state}
      className={cn(
        "min-h-10 rounded-md border px-3 text-sm font-medium transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-50",
        active ? "border-brand bg-teal-50 text-brand" : "border-line text-ink hover:bg-slate-100",
        className
      )}
      {...props}
    />
  );
}
