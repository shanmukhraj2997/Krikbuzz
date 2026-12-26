"use client";

import React, { useState } from "react";
import { cn } from "@/lib/utils";

/**
 * Lightweight, refined 3D cricket ball accent with gold seam & stadium pitch arcs.
 * Uses a Spline scene when NEXT_PUBLIC_SPLINE_SCENE_URL is set, otherwise renders
 * a crisp CSS/SVG fallback that loads instantaneously.
 */
export function CricketBall3D({ className }: { className?: string }) {
  const splineUrl = process.env.NEXT_PUBLIC_SPLINE_SCENE_URL?.trim();
  const [iframeFailed, setIframeFailed] = useState(false);

  if (splineUrl && !iframeFailed) {
    return (
      <div
        className={cn(
          "relative overflow-hidden rounded-full pointer-events-none select-none",
          className
        )}
        aria-hidden="true"
      >
        <iframe
          src={splineUrl}
          title="3D Cricket Ball Visual"
          className="h-full w-full border-0 opacity-95"
          loading="lazy"
          onError={() => setIframeFailed(true)}
        />
      </div>
    );
  }

  return (
    <div
      className={cn(
        "relative flex items-center justify-center pointer-events-none select-none",
        className
      )}
      aria-hidden="true"
    >
      {/* Delicate gold & white concentric pitch rings */}
      <div className="absolute inset-0 rounded-full border border-kb-gold/25" />
      <div className="absolute inset-3.5 rounded-full border border-dashed border-white/15" />
      <div className="absolute inset-2 rounded-full bg-kb-gold/10 blur-2xl" />

      {/* Classic red leather match ball with champagne gold stitching */}
      <div className="relative h-20 w-20 md:h-24 md:w-24 rounded-full animate-float-ball shadow-[0_22px_38px_rgba(7,31,21,0.55),inset_-10px_-14px_24px_rgba(40,6,8,0.75),inset_8px_8px_18px_rgba(255,228,210,0.34)] bg-[radial-gradient(circle_at_30%_26%,#ef5d5a_0%,#c93632_28%,#8f1f1d_62%,#4c0d0c_92%)]">
        {/* Soft specular sheen */}
        <div className="absolute top-3 left-4 h-4 w-7 rounded-full bg-white/30 blur-[3px] -rotate-[28deg]" />
        {/* Champagne stitched seam */}
        <svg viewBox="0 0 120 120" className="absolute inset-0 h-full w-full" fill="none">
          <path
            d="M18 22 C 50 42, 70 78, 102 98"
            stroke="#F5EBD3"
            strokeWidth="2.6"
            strokeDasharray="4 4"
            strokeLinecap="round"
            opacity="0.92"
          />
          <path
            d="M13 29 C 45 49, 65 85, 97 105"
            stroke="#C7A45B"
            strokeWidth="1.6"
            strokeDasharray="3 5"
            strokeLinecap="round"
            opacity="0.88"
          />
          <path
            d="M23 15 C 55 35, 75 71, 107 91"
            stroke="#C7A45B"
            strokeWidth="1.3"
            strokeDasharray="3 5"
            strokeLinecap="round"
            opacity="0.65"
          />
        </svg>
      </div>
    </div>
  );
}
