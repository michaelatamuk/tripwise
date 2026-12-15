"""Lightweight load/read sanity check for local or hosted TripWise.

Sends a mix of concurrent read/light-weight requests, checks status codes and
reports latency percentiles. Exit 0 when all requests succeed and p95 latency
stays within the threshold.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

DEFAULT_PATHS = [
    ("GET", "/health", None),
    ("GET", "/", None),
    ("GET", "/api/trips", None),
    ("GET", "/api/routing/status", None),
    ("GET", "/api/currency/snapshot", None),
    ("GET", "/static/js/helpers.js", None),
]


def _one(base: str, method: str, path: str, body: dict | None) -> tuple[int, float, str]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"} if data else {})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            r.read()
            return r.status, (time.perf_counter() - t0) * 1000.0, ""
    except Exception as exc:
        return 0, (time.perf_counter() - t0) * 1000.0, str(exc)[:160]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("TRIPWISE_URL", "http://localhost:3025"))
    ap.add_argument("--requests", type=int, default=60)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--p95-ms", type=float, default=3000.0)
    ap.add_argument("--max-errors", type=int, default=0)
    args = ap.parse_args(argv)
    base = args.url.rstrip("/")
    sample_trip = None
    try:
        with urllib.request.urlopen(base + "/api/trips", timeout=5) as r:
            trips = json.loads(r.read().decode("utf-8")).get("trips", [])
            sample_trip = trips[0]["id"] if trips else None
    except Exception:
        pass
    jobs = []
    for i in range(args.requests):
        if i % 10 == 9:
            plan = {"origin": "Paris", "tripType": "round_trip", "returnCity": "Paris",
                    "segments": [{"city": "Barcelona", "dateFrom": "2026-12-26", "dateTo": "2026-12-28"},
                                 {"city": "Girona", "dateFrom": "2026-12-28", "dateTo": "2026-12-30"}]}
            jobs.append(("POST", "/api/multicity/plan", plan))
        elif sample_trip and i % 7 == 0:
            jobs.append(("GET", f"/api/trips/{sample_trip}/today?demoDay=1&demoTime=10:00", None))
        else:
            jobs.append(DEFAULT_PATHS[i % len(DEFAULT_PATHS)])
    results = []
    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        for res in pool.map(lambda j: _one(base, *j), jobs):
            results.append(res)
    lat = sorted(r[1] for r in results)
    statuses = [r[0] for r in results]
    errors = [r for r in results if r[0] < 200 or r[0] >= 300]
    p50 = statistics.median(lat) if lat else 0.0
    p95 = lat[max(0, int(round(0.95 * (len(lat) - 1))))] if lat else 0.0
    p99 = lat[max(0, int(round(0.99 * (len(lat) - 1))))] if lat else 0.0
    ok = len(errors) <= args.max_errors and p95 <= args.p95_ms
    print(f"TripWise load sanity: {len(results)} requests, concurrency {args.concurrency}")
    print(f"  statuses: ok={sum(1 for s in statuses if 200 <= s < 300)} errors={len(errors)}")
    print(f"  latency ms: p50={p50:.1f} p95={p95:.1f} p99={p99:.1f} max={max(lat) if lat else 0:.1f} (limit p95 {args.p95_ms:.0f})")
    for e in errors[:5]:
        print("  error:", e)
    print("Load sanity:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
