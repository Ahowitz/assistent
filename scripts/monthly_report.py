"""Monthly report for a client: volume, top questions, gaps and handovers.

  python -m scripts.monthly_report lindegaarden            # last 30 days
  python -m scripts.monthly_report lindegaarden 2026-11    # a calendar month
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from datetime import datetime

from app.config import DATA_DIR, get_client
from app.store import db


def period(arg: str | None) -> tuple[float, float, str]:
    if not arg:
        end = time.time()
        return end - 30 * 86400, end, "de seneste 30 dage"
    start = datetime.strptime(arg, "%Y-%m")
    nxt = datetime(start.year + (start.month == 12), start.month % 12 + 1, 1)
    return start.timestamp(), nxt.timestamp(), start.strftime("%B %Y")


def main(client_id: str, month: str | None) -> None:
    cfg = get_client(client_id)
    t0, t1, label = period(month)
    with db() as con:
        rows = con.execute(
            "SELECT question, sources, mode, handover, rule, session FROM messages "
            "WHERE client=? AND ts>=? AND ts<?", (client_id, t0, t1)).fetchall()
        handovers = con.execute(
            "SELECT COUNT(*) FROM handovers WHERE client=? AND ts>=? AND ts<?", (client_id, t0, t1)).fetchone()[0]

    total = len(rows)
    sessions = len({r[5] for r in rows if r[5]})
    topics = Counter()
    for r in rows:
        for s in json.loads(r[1]):
            e = cfg.entry(s)
            topics[e.title if e else s] += 1
    unknown = [r[0] for r in rows if r[2] in ("unknown",) or r[4] in ("unknown_question", "no_source")]
    rules = Counter(r[4] for r in rows if r[2] == "rule")
    answered = sum(1 for r in rows if r[1] != "[]")

    lines = [
        f"# Månedsrapport: {cfg.name}",
        f"Periode: {label}",
        "",
        "## Overblik",
        f"- Samtaler: {sessions}",
        f"- Spørgsmål i alt: {total}",
        f"- Besvaret ud fra jeres viden: {answered} ({round(100*answered/total) if total else 0}%)",
        f"- Sendt videre til en medarbejder: {handovers}",
        "",
        "## Hvad kunderne spørger om",
        *[f"- {t}: {n}" for t, n in topics.most_common(10)],
        "",
        "## Spørgsmål assistenten ikke kunne svare på",
        "Overvej at tilføje svar på disse til vidensbasen:",
        *([f"- {q}" for q in unknown[:25]] or ["- Ingen"]),
        "",
        "## Sikkerhedsregler, der blev brugt",
        *([f"- {r}: {n}" for r, n in rules.most_common()] or ["- Ingen"]),
    ]
    out = DATA_DIR / "reports"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"maanedsrapport-{client_id}-{month or time.strftime('%Y-%m-%d')}.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nGemt: {path}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("Brug: python -m scripts.monthly_report <client-id> [YYYY-MM]")
    main(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else None)
