"""
50-client WebSocket fan-out load test for Krikbuzz Live.

Usage:
    python scripts/load_test_ws.py --clients 50 --duration 15 \
        --ws-url ws://localhost:8000/ws --match-id demo

Measures:
  - Delivery reception per client
  - Sequence ordering violations
  - Missing events across the observed window
  - Duplicate events per client
  - Fan-out spread latency (first client arrival -> last client arrival per seq)
"""

import argparse
import asyncio
import json
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List

import websockets


@dataclass
class ClientStats:
    client_id: int
    seqs: List[int] = field(default_factory=list)
    duplicates: int = 0
    out_of_order: int = 0
    errors: List[str] = field(default_factory=list)


async def run_client(
    client_id: int,
    ws_url: str,
    match_id: str,
    since: int,
    stop_event: asyncio.Event,
    arrivals: Dict[int, List[float]],
) -> ClientStats:
    stats = ClientStats(client_id=client_id)
    seen = set()
    last_seq = 0
    url = f"{ws_url}?matchId={match_id}&since={since}"
    try:
        async with websockets.connect(url, ping_interval=20, open_timeout=10) as ws:
            while not stop_event.is_set():
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                data = json.loads(raw)
                if data.get("type") != "ball":
                    continue
                now = time.perf_counter()
                seq = int(data["seq"])
                if seq in seen:
                    stats.duplicates += 1
                    continue
                seen.add(seq)
                if seq < last_seq:
                    stats.out_of_order += 1
                last_seq = seq
                stats.seqs.append(seq)
                arrivals[seq].append(now)
    except Exception as exc:
        stats.errors.append(str(exc))
    return stats


async def main() -> None:
    parser = argparse.ArgumentParser(description="Krikbuzz Live 50-client WS load tester")
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--duration", type=float, default=15.0)
    parser.add_argument("--ws-url", type=str, default="ws://localhost:8000/ws")
    parser.add_argument("--match-id", type=str, default="demo")
    parser.add_argument("--since", type=int, default=0)
    args = parser.parse_args()

    print(
        f"Connecting {args.clients} WebSocket clients to "
        f"{args.ws_url}?matchId={args.match_id}&since={args.since} for {args.duration:.1f}s..."
    )
    stop_event = asyncio.Event()
    arrivals: Dict[int, List[float]] = defaultdict(list)

    tasks = [
        asyncio.create_task(
            run_client(i, args.ws_url, args.match_id, args.since, stop_event, arrivals)
        )
        for i in range(args.clients)
    ]

    await asyncio.sleep(args.duration)
    stop_event.set()
    results = await asyncio.gather(*tasks)

    all_seqs = sorted({seq for s in results for seq in s.seqs})
    total_dups = sum(s.duplicates for s in results)
    total_ooo = sum(s.out_of_order for s in results)
    total_errors = sum(len(s.errors) for s in results)

    missing_total = 0
    for s in results:
        if all_seqs:
            expected = set(all_seqs)
            missing_total += len(expected - set(s.seqs))

    spreads_ms = []
    for seq in all_seqs:
        times = arrivals.get(seq, [])
        if len(times) >= 2:
            spreads_ms.append((max(times) - min(times)) * 1000.0)

    max_spread = max(spreads_ms) if spreads_ms else 0.0
    avg_spread = (sum(spreads_ms) / len(spreads_ms)) if spreads_ms else 0.0

    print("\n=== Krikbuzz Live WebSocket Load Test Report ===")
    print(f"Clients:            {args.clients}")
    print(f"Client errors:      {total_errors}")
    print(f"Unique balls seen:  {len(all_seqs)} ({all_seqs[0]}..{all_seqs[-1]})" if all_seqs else "Unique balls seen:  0")
    print(f"Missing deliveries: {missing_total}")
    print(f"Duplicate events:   {total_dups}")
    print(f"Out-of-order:       {total_ooo}")
    print(f"Avg fan-out spread: {avg_spread:.2f} ms")
    print(f"Max fan-out spread: {max_spread:.2f} ms")
    target_ok = max_spread < 1000.0 and total_errors == 0 and total_dups == 0 and total_ooo == 0
    print(f"Target (<1000 ms, 0 errors/dups/OOO): {'PASS' if target_ok else 'CHECK RESULTS'}")


if __name__ == "__main__":
    asyncio.run(main())
