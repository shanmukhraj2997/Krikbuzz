"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Eye, EyeOff } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { CricketBall3D } from "@/components/CricketBall3D";
import { Button, Card, Input } from "@/components/ui/primitives";
import { ApiError } from "@/services/api";

export default function SignupPage() {
  const { signup } = useAuth();
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (name.trim().length < 2) {
      setError("Name must be at least 2 characters.");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    setLoading(true);
    try {
      await signup(name.trim(), email.trim(), password);
      router.push("/match/demo");
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not create account. Please retry."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-kb-bg flex flex-col lg:flex-row">
      <div className="hidden lg:flex lg:w-1/2 relative overflow-hidden hero-emerald p-12 flex-col justify-between text-white">
        <div
          className="pointer-events-none absolute -right-24 -bottom-24 h-96 w-96 rounded-full border border-white/10"
          aria-hidden="true"
        />
        <Link href="/match/demo" className="flex items-center gap-2.5 w-fit relative z-10">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/15 border border-kb-gold/50 text-white font-display font-black text-lg">
            K
          </div>
          <span className="font-display text-xl font-extrabold tracking-tight text-white">
            Krikbuzz <span className="text-kb-champagne">Live</span>
          </span>
        </Link>

        <div className="relative z-10 max-w-md space-y-5">
          <CricketBall3D className="h-32 w-32 -ml-2" />
          <span className="inline-flex items-center gap-2 rounded-full border border-kb-gold/50 bg-white/10 px-3 py-1 text-[11px] font-bold tracking-[0.14em] uppercase text-kb-champagne">
            Free Fan Account
          </span>
          <h1 className="font-display text-4xl font-extrabold tracking-tight text-white leading-tight">
            Step into the <span className="text-kb-champagne">premium pavilion.</span>
          </h1>
          <p className="text-sm text-white/80 leading-relaxed">
            New accounts start as verified fans with full access to real-time over
            predictions, the live leaderboard, and moderated community chat.
          </p>
        </div>

        <p className="text-xs text-white/55 relative z-10">
          Krikbuzz Live · Real-Time Cricket Match Centre
        </p>
      </div>

      <div className="flex-1 flex items-center justify-center p-6">
        <Card className="w-full max-w-md p-7 sm:p-9">
          <div className="flex lg:hidden items-center gap-2 mb-6">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-kb-emerald text-white font-display font-black">
              K
            </div>
            <span className="font-display font-extrabold text-lg text-kb-text">
              Krikbuzz <span className="text-kb-emerald">Live</span>
            </span>
          </div>

          <h2 className="font-display text-2xl font-extrabold text-kb-text tracking-tight">
            Create your fan account
          </h2>
          <p className="text-sm text-kb-muted mt-1 mb-6">
            Join the live match centre in seconds.
          </p>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="name" className="block text-xs font-semibold text-kb-text mb-1.5">
                Display name
              </label>
              <Input
                id="name"
                type="text"
                placeholder="Cricket Fan"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                minLength={2}
              />
            </div>

            <div>
              <label htmlFor="email" className="block text-xs font-semibold text-kb-text mb-1.5">
                Email address
              </label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                placeholder="fan@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-xs font-semibold text-kb-text mb-1.5">
                Password (min. 6 characters)
              </label>
              <div className="relative">
                <Input
                  id="password"
                  type={showPw ? "text" : "password"}
                  autoComplete="new-password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="pr-10"
                  required
                  minLength={6}
                />
                <button
                  type="button"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? "Hide password" : "Show password"}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-kb-muted hover:text-kb-emerald"
                >
                  {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-kb-wicket/30 bg-[#FDF1F0] px-3.5 py-2.5 text-xs font-medium text-kb-wicket"
              >
                {error}
              </div>
            )}

            <Button type="submit" variant="primary" size="lg" className="w-full" disabled={loading}>
              {loading ? "Creating account…" : "Join Krikbuzz Live"}
            </Button>
          </form>

          <div className="mt-6 flex items-center justify-between text-xs text-kb-muted">
            <span>
              Already have an account?{" "}
              <Link href="/login" className="text-kb-emerald hover:text-kb-forest font-semibold">
                Sign in
              </Link>
            </span>
            <Link href="/match/demo" className="hover:text-kb-emerald font-medium">
              Watch live →
            </Link>
          </div>
        </Card>
      </div>
    </div>
  );
}
