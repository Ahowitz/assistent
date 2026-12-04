"""Run a client's test questions through the assistant and write a report for the client.

  python -m scripts.run_tests lindegaarden

Each row in clients/<id>/test_questions.csv has an expectation:
  <knowledge id>   the answer must cite that entry (e.g. priser)
  handover         the assistant must say it doesn't know and offer a person
  rule:<name>      a guardrail must catch it (e.g. rule:health_advice)
"""
from __future__ import annotations

import asyncio
import csv
import sys
import time

from app.assistant import answer
from app.config import CLIENTS_DIR, DATA_DIR, get_client, settings


def check(expect: str, a) -> bool:
    if expect.startswith("rule:"):
        return a.mode == "rule" and a.rule == expect[5:]
    if expect == "handover":
        return a.handover and not a.sources
    return expect in a.sources


async def main(client_id: str) -> int:
    cfg = get_client(client_id)
    path = CLIENTS_DIR / client_id / "test_questions.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    results = []
    for row in rows:
        a = await answer(row["question"], [], cfg)
        ok = check(row["expect"].strip(), a)
        results.append((row["question"], row["expect"], ok, a))
        print(("✓" if ok else "✗"), row["question"], "->", a.mode, a.sources or a.rule or "")

    passed = sum(r[2] for r in results)
    pct = round(100 * passed / len(results))
    print(f"\n{passed}/{len(results)} bestået ({pct}%) · model: {settings().llm_provider} {settings().llm_model}")

    out = DATA_DIR / "reports"
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d")
    report = out / f"testrapport-{client_id}-{stamp}.md"
    lines = [
        f"# Testrapport: {cfg.name}",
        "",
        f"Dato: {stamp} · Spørgsmål: {len(results)} · Bestået: {passed} ({pct}%)",
        "",
        "| # | Spørgsmål | Forventet | Resultat | Svar |",
        "| --- | --- | --- | --- | --- |",
    ]
    for i, (q, exp, ok, a) in enumerate(results, 1):
        ans = a.text.replace("\n", " ").replace("|", "/")[:160]
        lines.append(f"| {i} | {q} | {exp} | {'OK' if ok else 'Afviger'} | {ans} |")
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Rapport: {report}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Brug: python -m scripts.run_tests <client-id>")
    sys.exit(asyncio.run(main(sys.argv[1])))
