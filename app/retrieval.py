"""Simple keyword search over a client's knowledge base.

Used (1) to answer without a model, and (2) to pick the most relevant entries for the prompt
when a knowledge base is large. Small businesses rarely need a vector database.
"""
from __future__ import annotations

import re

from .config import ClientConfig, KnowledgeEntry

STOP = set(
    "skal have hvad hvor hvordan hvornår jeg kan der det man med for til den har ikke jer "
    "min mit mine du dig vil gerne også eller som the and you your can how what when where "
    "does are is".split()
)


def _norm(s: str) -> str:
    return re.sub(r"[^a-zæøå0-9 ]", " ", s.lower())


def search(question: str, cfg: ClientConfig, limit: int = 5) -> list[tuple[KnowledgeEntry, int]]:
    words = [w for w in _norm(question).split() if len(w) > 2 and w not in STOP]
    scored = []
    for e in cfg.knowledge:
        hay = _norm(f"{e.title} {e.keywords}")
        body = _norm(e.text)
        score = 0
        for w in words:
            if w in hay:
                score += 3
            elif len(w) > 4 and w[:-2] in hay:
                score += 2
            elif w in body:
                score += 1
        if score:
            scored.append((e, score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:limit]


def context_entries(question: str, cfg: ClientConfig, max_entries: int = 25) -> list[KnowledgeEntry]:
    """Whole knowledge base when small; otherwise the best matches."""
    if len(cfg.knowledge) <= max_entries:
        return cfg.knowledge
    hits = [e for e, _ in search(question, cfg, limit=max_entries)]
    return hits or cfg.knowledge[:max_entries]
