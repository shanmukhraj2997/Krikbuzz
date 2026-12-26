import { Redis } from "@upstash/redis";

/**
 * Server-side Upstash Redis REST client (reads UPSTASH_REDIS_REST_URL and
 * UPSTASH_REDIS_REST_TOKEN from environment variables).
 *
 * IMPORTANT: Import this ONLY in server-side Next.js code (Server Components,
 * Route Handlers, Server Actions) — never in "use client" components.
 *
 * Note: The FastAPI backend connects to the same Upstash database via `REDIS_URL`
 * (rediss://...) using redis-py for WebSocket Pub/Sub and atomic Lua rate limiting.
 */
export const redis = Redis.fromEnv();
