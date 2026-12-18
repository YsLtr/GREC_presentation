#!/usr/bin/env python3
"""Reproducible live checks for the deployed GREC v2.7 instance.

The six measured categories are compared with data/recommendations.json.
Additional checks cover the Steam detail cache, input boundaries, CORS
preflight, the detail endpoint, and the 1 second / 429 sequence.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parents[1]
FAILURES: list[str] = []


def check(condition: bool, message: str) -> None:
    if condition:
        print(f"  PASS  {message}")
    else:
        FAILURES.append(message)
        print(f"  FAIL  {message}")


def post(base: str, session: requests.Session, path: str, payload: dict, timeout: float = 90.0) -> tuple[int, Any, float]:
    start = time.perf_counter()
    response = session.post(base + path, json=payload, timeout=timeout)
    elapsed = (time.perf_counter() - start) * 1000
    try:
        body = response.json()
    except ValueError:
        body = response.text
    return response.status_code, body, elapsed


def get(base: str, session: requests.Session, path: str, params: dict | None = None, timeout: float = 30.0) -> tuple[int, Any, float]:
    start = time.perf_counter()
    response = session.get(base + path, params=params or {}, timeout=timeout)
    elapsed = (time.perf_counter() - start) * 1000
    try:
        body = response.json()
    except ValueError:
        body = response.text
    return response.status_code, body, elapsed


def check_reproducibility(base: str) -> None:
    print("\n[1] Six-category reproducibility")
    data = json.loads((ROOT / "data" / "recommendations.json").read_text(encoding="utf-8"))
    for category in data["categories"]:
        expected = category["recommend"]["response"]
        payload = {
            "games": [{"appid": game["appid"], "weight": game["weight"]} for game in category["inputs"]],
            "page": 1,
            "per_page": 12,
        }
        session = requests.Session()
        status, body, elapsed = post(base, session, "/api/recommend", payload)
        expected_ids = [item["appid"] for item in expected["recommendations"]]
        actual_ids = [item["appid"] for item in body.get("recommendations", [])] if isinstance(body, dict) else []
        check(status == 200, f"{category['slug']}: HTTP {status} in {elapsed:.1f} ms")
        check(actual_ids == expected_ids, f"{category['slug']}: 12 appid order matches the captured result")
        check(
            isinstance(body, dict) and body.get("total") == expected["total"] and body.get("total_pages") == expected["total_pages"],
            f"{category['slug']}: total={expected['total']} and total_pages={expected['total_pages']}",
        )
        time.sleep(1.3)


def check_cache(base: str) -> None:
    print("\n[2] Steam detail cache")
    appids = [570, 730, 440]
    session = requests.Session()
    payload = {"appids": appids}
    status1, body1, elapsed1 = post(base, session, "/api/game-details", payload)
    check(status1 == 200, f"first batch: HTTP {status1} in {elapsed1:.1f} ms")
    time.sleep(1.2)
    status2, body2, elapsed2 = post(base, session, "/api/game-details", payload)
    check(status2 == 200, f"second batch (same session): HTTP {status2} in {elapsed2:.1f} ms")
    check(body1 == body2, "same-session responses are identical")
    fresh = requests.Session()
    status3, body3, elapsed3 = post(base, fresh, "/api/game-details", payload)
    check(status3 == 200, f"third batch (fresh session): HTTP {status3} in {elapsed3:.1f} ms")
    check(body3 == body1, "cross-session response is identical")
    if elapsed2 < elapsed1 / 2 and elapsed1 > 100:
        print(f"  INFO  cold-looking first batch {elapsed1:.1f} ms -> cached {elapsed2:.1f} ms")
    else:
        print(f"  INFO  measured {elapsed1:.1f} ms -> {elapsed2:.1f} ms; the instance may already be warm")
    check(len(body1.get("details", {})) == len(appids), "three detail entries are returned")


def check_boundaries(base: str) -> None:
    print("\n[3] Boundary requests")
    # Search by appid and an empty query.
    session = requests.Session()
    status, body, elapsed = get(base, session, "/api/games", {"q": "324160"})
    games = body.get("games", []) if isinstance(body, dict) else []
    check(status == 200 and len(games) == 1 and games[0].get("appid") == 324160 and games[0].get("name") == "CLANNAD", f"appid search: HTTP {status}, one CLANNAD result ({elapsed:.1f} ms)")
    status, body, elapsed = get(base, session, "/api/games", {"q": ""})
    games = body.get("games", []) if isinstance(body, dict) else []
    check(status == 200 and len(games) == 10, f"empty search query returns the default 10 results ({elapsed:.1f} ms)")

    # Invalid recommendation inputs use separate sessions so each request has its own limiter bucket.
    status, body, elapsed = post(base, requests.Session(), "/api/recommend", {"games": [], "page": 1, "per_page": 12})
    check(status == 400 and body.get("error") == "No games provided", f"empty games: HTTP {status} ({elapsed:.1f} ms)")
    status, body, elapsed = post(base, requests.Session(), "/api/recommend", {"games": [{"appid": 324160}], "page": 1, "per_page": 12})
    check(status == 400 and "Invalid game data" in str(body.get("error", "")), f"missing weight: HTTP {status} ({elapsed:.1f} ms)")
    status, body, elapsed = post(base, requests.Session(), "/api/recommend", {"games": [{"appid": 324160, "weight": 0}, {"appid": 1144400, "weight": 0}], "page": 1, "per_page": 12})
    if status == 500:
        print(f"  OBSERVE  all-zero weights: HTTP 500 {body!r} ({elapsed:.1f} ms); this is the documented v2.7 boundary behavior")
        check(isinstance(body, dict) and "error" in body, "all-zero weights report a server-side error")
    elif status == 400:
        print(f"  PASS  all-zero weights now return HTTP 400 {body!r} ({elapsed:.1f} ms)")
    else:
        check(False, f"all-zero weights returned unexpected HTTP {status}: {body!r}")
    status, body, elapsed = post(base, requests.Session(), "/api/game-details", {"appids": []})
    check(status == 400 and body.get("error") == "No appids provided", f"empty appids: HTTP {status} ({elapsed:.1f} ms)")

    # CORS preflight with a JSON content type.
    origin = "http://example.test"
    session = requests.Session()
    response = session.options(
        base + "/api/recommend",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"},
        timeout=30,
    )
    headers = {key.lower(): value for key, value in response.headers.items()}
    check(response.status_code == 200, f"CORS preflight: HTTP {response.status_code}")
    check(headers.get("access-control-allow-origin") == origin, "CORS preflight echoes the request Origin")
    check("POST" in headers.get("access-control-allow-methods", ""), "CORS allows POST")
    check("content-type" in headers.get("access-control-allow-headers", "").lower(), "CORS allows the content-type request header")

    # Three consecutive details requests must not be blocked by the recommendation limiter.
    session = requests.Session()
    for number in range(1, 4):
        status, body, elapsed = post(base, session, "/api/game-details", {"appids": [570, 730]})
        check(status == 200 and len(body.get("details", {})) == 2, f"consecutive details request {number}: HTTP {status} ({elapsed:.1f} ms)")


def check_rate_limit(base: str) -> None:
    print("\n[4] 1 second interval and 429 recovery")
    payload = {"games": [{"appid": 324160, "weight": 1.0}], "page": 1, "per_page": 12}
    session = requests.Session()
    status1, body1, elapsed1 = post(base, session, "/api/recommend", payload)
    check(status1 == 200, f"first request: HTTP {status1} ({elapsed1:.1f} ms)")
    status2, body2, elapsed2 = post(base, session, "/api/recommend", payload)
    check(status2 == 429, f"immediate second request: HTTP {status2} ({elapsed2:.1f} ms)")
    check(isinstance(body2, dict) and "error" in body2, "immediate second request returns an error message")
    time.sleep(1.3)
    status3, body3, elapsed3 = post(base, session, "/api/recommend", payload)
    check(status3 == 200, f"request after a 1.3 s wait: HTTP {status3} ({elapsed3:.1f} ms)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--base-url",
        default=None,
        help="部署实例地址，也可以通过环境变量 GREC_BASE_URL 提供。",
    )
    args = parser.parse_args()
    base = (args.base_url or os.environ.get("GREC_BASE_URL") or "").rstrip("/")
    if not base:
        parser.error("请通过 --base-url 或环境变量 GREC_BASE_URL 指定部署实例地址。")
    print(f"GREC deployment checks: {base}")
    try:
        check_reproducibility(base)
        check_cache(base)
        check_boundaries(base)
        check_rate_limit(base)
    except requests.RequestException as error:
        print(f"NETWORK ERROR: {error}")
        raise SystemExit(2)

    if FAILURES:
        print(f"\n{len(FAILURES)} check(s) failed:")
        for failure in FAILURES:
            print(f"  - {failure}")
        raise SystemExit(1)
    print("\nAll checks passed. The all-zero-weight 500 is reported as observed v2.7 boundary behavior.")


if __name__ == "__main__":
    main()
