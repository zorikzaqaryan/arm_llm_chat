"""Compare several kit runs on the same questions: one table, confidence intervals, paired wins and losses.

    .venv/bin/python -m evaluation.kit_compare --baseline qwen/qwen3.5-35b-a3b --out evaluation/results/x.md \
        evaluation/results/local/bench/*.scenarios.json

The interval is a bootstrap over questions (95%). Models whose paired difference to the baseline is not
significant (exact sign test on the questions where they differ) should be treated as equal.
"""

from __future__ import annotations

import argparse
import json
import math
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def bootstrap(points: Sequence[float], rounds: int = 2000) -> tuple[float, float]:
    rng = random.Random(7)
    means = sorted(sum(rng.choices(points, k=len(points))) / len(points) for _ in range(rounds))
    return round(means[int(rounds * 0.025)], 3), round(means[int(rounds * 0.975) - 1], 3)


def paired(a: Mapping[str, float], b: Mapping[str, float]) -> tuple[int, int, float]:
    """Questions where a beats b, where b beats a, and the two-sided sign test p-value."""
    common = a.keys() & b.keys()
    wins, losses = sum(a[i] > b[i] for i in common), sum(a[i] < b[i] for i in common)
    n = wins + losses
    if not n:
        return 0, 0, 1.0
    tail = sum(math.comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n
    return wins, losses, round(min(1.0, 2 * tail), 3)


def _points(report: Mapping[str, Any]) -> dict[str, float]:
    return {r["id"]: r["points"] for r in report["items"] if r.get("points") is not None}


def _f(v: Any) -> str:
    return "–" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v))


def render(reports: Sequence[Mapping[str, Any]], baseline: str) -> str:
    base = next((r for r in reports if r["generator_model"] == baseline), None)
    ranked = sorted(reports, key=lambda r: -(r["summary"]["answers"].get("score") or 0))
    first = ranked[0]
    lines = [
        f"Dataset `{first['environment']['dataset']}`, mode `{first['mode']}`, judge `{first['judge_model']}`.",
        "",
        "| Model | n | Score | 95% interval | Correct | Grounded | Critical errors | Good Armenian | "
        "vs baseline (win/loss, p) | p50 s | p95 s | USD / 1000 | Errors |",
        "|---" * 13 + "|",
    ]
    for r in ranked:
        a, s, points = r["summary"]["answers"], r["summary"], _points(r)
        low, high = bootstrap(list(points.values())) if points else (0.0, 0.0)
        versus = "baseline"
        if base is not None and r is not base:
            w, loss, p = paired(points, _points(base))
            versus = f"{w}/{loss}, p={p}"
        lines.append(
            f"| {Path(str(r['generator_model'])).name} | {a['n']} | {a.get('score', 0):.3f} | {low:.2f}–{high:.2f} | "
            f"{_f(a.get('correct_rate'))} | {_f(a.get('grounded_rate'))} | {_f(a.get('critical_errors'))} | "
            f"{_f(a.get('language_good_rate'))} | {versus} | {_f(s['latency_seconds']['p50'])} | "
            f"{_f(s['latency_seconds']['p95'])} | {_f(r['cost_usd']['generator_per_1000_questions'])} | "
            f"{s['outcomes'].get('error', 0)} |"
        )
    topics = sorted({t for r in ranked for t in r["summary"]["answers_by"]["topic"]})
    languages = sorted({t for r in ranked for t in r["summary"]["answers_by"]["language"]})
    behaviors = sorted({b for r in ranked for b in r["summary"]["answers"].get("by_behavior", {})})
    lines += ["", "| Model | " + " | ".join([*behaviors, *languages, *topics]) + " |"]
    lines.append("|---" * (1 + len(behaviors) + len(languages) + len(topics)) + "|")
    for r in ranked:
        s = r["summary"]
        cells = [s["answers"].get("by_behavior", {}).get(b) for b in behaviors]
        cells += [s["answers_by"]["language"].get(x, {}).get("score") for x in languages]
        cells += [s["answers_by"]["topic"].get(x, {}).get("score") for x in topics]
        lines.append(f"| {Path(str(r['generator_model'])).name} | " + " | ".join(_f(c) for c in cells) + " |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("reports", nargs="+")
    p.add_argument("--baseline", default="qwen/qwen3.5-35b-a3b")
    p.add_argument("--out")
    args = p.parse_args(argv)
    reports = [json.loads(Path(x).read_text(encoding="utf-8")) for x in args.reports]
    if len({(r["environment"]["dataset_sha256"], r["mode"]) for r in reports}) != 1:
        raise SystemExit("reports use different datasets or modes; compare one suite and mode at a time")
    text = render(reports, args.baseline)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
