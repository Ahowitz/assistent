"""Safety checks before and after the model.

Before: fixed replies for topics the assistant must never handle (per client, in config.yaml).
After:  the answer must cite real knowledge entries, and every number in it must exist in
        those entries. This stops invented prices, times and phone numbers.
"""
from __future__ import annotations

import re

from .config import ClientConfig, Rule

NUM_RE = re.compile(r"\d[\d.,:–-]*\d|\d")


def precheck(question: str, cfg: ClientConfig) -> Rule | None:
    for rule in cfg.rules:
        if rule.pattern.search(question):
            return rule
    return None


def _numbers(text: str) -> set[str]:
    out = set()
    for n in NUM_RE.findall(text):
        for part in re.split(r"[–:-]", n):
            digits = re.sub(r"[.,]", "", part)
            if digits:
                out.add(digits.lstrip("0") or "0")
    return out


def numbers_supported(answer: str, source_texts: list[str]) -> bool:
    """True if every number in the answer also appears in the cited knowledge."""
    allowed = _numbers(" ".join(source_texts))
    return _numbers(answer) <= allowed


PII_PATTERNS = [
    (re.compile(r"\b\d{6}-?\d{4}\b"), "[CPR]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"(?<!\d)(?:\+45[\s-]?)?(?:\d{2}[\s-]?){3}\d{2}(?!\d)"), "[TLF]"),
]


def mask_pii(text: str) -> str:
    """Remove obvious personal data before anything is written to the logs."""
    for pattern, repl in PII_PATTERNS:
        text = pattern.sub(repl, text)
    return text
