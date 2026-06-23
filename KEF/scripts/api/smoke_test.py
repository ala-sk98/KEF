#!/usr/bin/env python3
"""Smoke test for the API server.

Tests endpoint routing and schemas against a running local API server.

Usage:
    python -m src.api &   # start server in background
    python scripts/api/smoke_test.py
"""

import sys
import time

import httpx

BASE_URL = "http://localhost:8080"


def _check(label: str, resp: httpx.Response, expected_status: int = 200) -> bool:
    """Check a response status and print result."""
    ok = resp.status_code == expected_status
    icon = "OK" if ok else "FAIL"
    print(f"  {icon} {label}: {resp.status_code} (expected {expected_status})")
    if not ok:
        try:
            print(f"    Body: {resp.json()}")
        except Exception:
            print(f"    Body: {resp.text[:200]}")
    return ok


def main() -> None:
    """Run smoke tests against all API endpoints."""
    client = httpx.Client(base_url=BASE_URL, timeout=10.0, follow_redirects=True)
    passed = 0
    failed = 0

    # Health check
    try:
        resp = client.get("/api/v1/health")
    except httpx.ConnectError:
        print(f"ERROR: Cannot connect to {BASE_URL}")
        print("Start the API first: python -m src.api")
        sys.exit(1)

    print("\n=== Health ===")
    if _check("GET /health", resp):
        passed += 1
    else:
        failed += 1
    if _check("GET /health/ready", client.get("/api/v1/health/ready")):
        passed += 1
    else:
        failed += 1

    print("\n=== Config ===")
    if _check("GET /config", client.get("/api/v1/config/")):
        passed += 1
    else:
        failed += 1
    if _check("GET /config/concurrency", client.get("/api/v1/config/concurrency")):
        passed += 1
    else:
        failed += 1
    if _check("PUT /config/concurrency", client.put("/api/v1/config/concurrency", json={"qa_generation": 5})):
        passed += 1
    else:
        failed += 1

    print("\n=== Jobs ===")
    if _check("GET /jobs (empty)", client.get("/api/v1/jobs")):
        passed += 1
    else:
        failed += 1
    if _check("POST /jobs (invalid type -> 422)", client.post("/api/v1/jobs", json={"job_type": "invalid"}), 422):
        passed += 1
    else:
        failed += 1
    if _check("GET /jobs/missing (404)", client.get("/api/v1/jobs/nonexistent"), 404):
        passed += 1
    else:
        failed += 1

    resp = client.post(
        "/api/v1/jobs",
        json={"job_type": "qa_generation", "params": {"doc_type": "air_canada", "dry_run": True}},
    )
    if resp.status_code == 201:
        if _check("POST /jobs (create)", resp, 201):
            passed += 1
        else:
            failed += 1
        job_id = resp.json()["job_id"]
        if _check(f"GET /jobs/{job_id[:8]}", client.get(f"/api/v1/jobs/{job_id}")):
            passed += 1
        else:
            failed += 1
    else:
        if not _check("POST /jobs (create)", resp, 201):
            failed += 1

    print("\n=== Pipelines ===")
    if _check("GET /pipelines (empty)", client.get("/api/v1/pipelines")):
        passed += 1
    else:
        failed += 1
    if _check(
        "POST /pipelines (missing params -> 422)",
        client.post("/api/v1/pipelines", json={"preset": "generate_and_evaluate", "params": {}}),
        422,
    ):
        passed += 1
    else:
        failed += 1
    if _check(
        "POST /pipelines (bad preset -> 422)",
        client.post("/api/v1/pipelines", json={"preset": "bad", "params": {}}),
        422,
    ):
        passed += 1
    else:
        failed += 1
    if _check("GET /pipelines/missing (404)", client.get("/api/v1/pipelines/nonexistent"), 404):
        passed += 1
    else:
        failed += 1

    print("\n=== Artifacts ===")
    if _check("GET /artifacts/documents", client.get("/api/v1/artifacts/documents?doc_type=air_canada")):
        passed += 1
    else:
        failed += 1
    if _check("GET /artifacts/qa-pairs", client.get("/api/v1/artifacts/qa-pairs")):
        passed += 1
    else:
        failed += 1
    if _check("GET /artifacts/evaluations", client.get("/api/v1/artifacts/evaluations")):
        passed += 1
    else:
        failed += 1

    # Summary
    total = passed + failed
    print(f"\n{'=' * 40}")
    print(f"  Results: {passed}/{total} passed, {failed} failed")
    print(f"{'=' * 40}")

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
