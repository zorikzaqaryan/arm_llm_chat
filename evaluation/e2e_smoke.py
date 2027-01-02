"""End-to-end smoke test against a running stack, over the public HTTP API (real models).

    docker compose run --rm -v "$PWD/secrets/bootstrap_password.txt:/run/secrets/pw:ro" api \
        python -m evaluation.e2e_smoke --username manager --password-file /run/secrets/pw \
        --kb "Բանկային գործունեություն" --question "..." --expect-text "..."

Reports which path ran (REAL_STACK). Never prints the password or token.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--api", default="http://api:8000")
    p.add_argument("--username", required=True)
    p.add_argument("--password-file", required=True)
    p.add_argument("--kb", required=True, help="knowledge base title")
    p.add_argument("--question", action="append", required=True)
    p.add_argument(
        "--expect-text",
        action="append",
        default=[],
        help="text that must appear in a cited source excerpt (one per question)",
    )
    args = p.parse_args(argv)

    http = httpx.Client(base_url=args.api, timeout=httpx.Timeout(30, read=900))
    password = Path(args.password_file).read_text(encoding="utf-8").strip()
    token = http.post("/api/v1/auth/login", json={"username": args.username, "password": password}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    kbs = [k for k in http.get("/api/v1/knowledge-bases", headers=h).json() if k["title"] == args.kb]
    if not kbs:
        print(f"knowledge base {args.kb!r} not found", file=sys.stderr)
        return 1
    conv = http.post("/api/v1/conversations", headers=h, json={"knowledge_base_ids": [kbs[0]["id"]]}).json()
    report: dict[str, Any] = {"path": "REAL_STACK", "cases": []}
    ok = True
    for i, question in enumerate(args.question):
        started = time.monotonic()
        events: list[dict[str, Any]] = []
        with http.stream(
            "POST",
            f"/api/v1/conversations/{conv['id']}/messages",
            headers=h,
            json={"question": question, "idempotency_key": str(uuid.uuid4())},
        ) as resp:
            for line in resp.iter_lines():
                if line.strip():
                    events.append(json.loads(line))
        answer = next((e["data"]["message"] for e in events if e["type"] == "answer"), None)
        error = next((e["data"] for e in events if e["type"] == "error"), None)
        case: dict[str, Any] = {
            "question": question,
            "seconds": round(time.monotonic() - started, 1),
            "events": [e["type"] for e in events if e["type"] != "heartbeat"],
            "heartbeats": sum(1 for e in events if e["type"] == "heartbeat"),
        }
        if answer is None:
            case["error"] = error
            ok = False
        else:
            run = http.get(f"/api/v1/chat-runs/{events[0]['run_id']}", headers=h).json()
            case.update(
                {
                    "status": answer["answer_status"],
                    "answer": [p["text"] for p in answer["paragraphs"]],
                    "citations": [
                        {"marker": s["marker"], "location": s["location"], "pages": s["pages"]}
                        for s in answer["sources"]
                    ],
                    "run_status_via_recovery_endpoint": run["status"],
                }
            )
            if i < len(args.expect_text):
                needle = args.expect_text[i]
                case["expected_text_in_cited_source"] = any(needle in s["excerpt"] for s in answer["sources"])
                ok = ok and case["expected_text_in_cited_source"]
        report["cases"].append(case)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
