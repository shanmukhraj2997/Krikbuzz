import * as React from "react";
import { cn } from "@/lib/utils";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "outline" | "gold";
  size?: "sm" | "md" | "lg";
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "primary", size = "md", ...props }, ref) => {
    const variants: Record<string, string> = {
      primary:
        "bg-kb-emerald text-white font-semibold hover:bg-kb-emerald-hover active:bg-kb-forest shadow-sm shadow-kb-emerald/20",
      secondary:
        "bg-kb-mint text-kb-forest font-semibold hover:bg-[#d8ede0] border border-transparent",
      outline:
        "bg-white text-kb-text font-medium border border-kb-border hover:border-kb-emerald/40 hover:text-kb-emerald",
      ghost:
        "bg-transparent text-kb-muted font-medium hover:text-kb-forest hover:bg-kb-mint/60",
      gold:
        "bg-kb-champagne text-[#6B531B] font-semibold border border-kb-gold/60 hover:bg-[#efe0bc]",
      danger:
        "bg-[#FDF1F0] text-kb-wicket font-semibold border border-kb-wicket/30 hover:bg-[#fbe3e1]",
    };
    const sizes: Record<string, string> = {
      sm: "h-8 px-3 text-xs rounded-lg gap-1.5",
      md: "h-10 px-4 text-sm rounded-xl gap-2",
      lg: "h-11 px-5 text-sm rounded-xl gap-2",
    };
    return (
      <button
        ref={ref}
        className={cn(
          "inline-flex items-center justify-center transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-kb-emerald/40 focus-visible:ring-offset-2 focus-visible:ring-offset-white disabled:opacity-50 disabled:cursor-not-allowed",
          variants[variant],
          sizes[size],
          className
        )}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";

export function Card({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-kb-border bg-kb-card shadow-card",
        className
      )}
      {...props}
    />
  );
}

export function Input({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "w-full h-10 rounded-xl border border-kb-border bg-kb-bg px-3.5 text-sm text-kb-text placeholder:text-kb-muted/75 focus:outline-none focus:bg-white focus:ring-2 focus:ring-kb-emerald/25 focus:border-kb-emerald transition",
        className
      )}
      {...props}
    />
  );
}

export function Badge({
  className,
  variant = "neutral",
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  variant?: "neutral" | "live" | "emerald" | "gold" | "wicket" | "extra" | "solid-emerald";
}) {
  const styles: Record<string, string> = {
    neutral: "bg-[#F1F5F2] text-kb-muted border-kb-border",
    live: "bg-kb-mint text-kb-emerald border-kb-emerald/25",
    emerald: "bg-kb-mint text-kb-success border-kb-success/20",
    "solid-emerald": "bg-kb-emerald text-white border-kb-gold/60",
    gold: "bg-kb-champagne text-[#7D6021] border-kb-gold/55",
    wicket: "bg-[#FDF1F0] text-kb-wicket border-kb-wicket/30",
    extra: "bg-[#FDF5E6] text-[#8F6518] border-[#E7C983]",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide",
        styles[variant],
        className
      )}
      {...props}
    />
  );
}
