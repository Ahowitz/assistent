"""Settings (from environment) and per-client configuration (from clients/<id>/)."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Read KEY=value lines from .env (if present) without overriding real environment variables."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(ROOT / ".env")
CLIENTS_DIR = Path(os.getenv("CLIENTS_DIR", ROOT / "clients"))
DATA_DIR = Path(os.getenv("DATA_DIR", ROOT / "data"))

CLIENT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")


@dataclass
class Settings:
    llm_provider: str = os.getenv("LLM_PROVIDER", "none")  # openai | anthropic | none
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "")
    llm_timeout: float = float(os.getenv("LLM_TIMEOUT", "30"))
    log_retention_days: int = int(os.getenv("LOG_RETENTION_DAYS", "90"))
    rate_limit_per_minute: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", "20"))
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from: str = os.getenv("SMTP_FROM", "")
    public_base_url: str = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000")


@lru_cache
def settings() -> Settings:
    return Settings()


@dataclass
class KnowledgeEntry:
    id: str
    title: str
    text: str
    keywords: str = ""
    book: bool = False


@dataclass
class Rule:
    """A guardrail: if the pattern matches the question, reply with a fixed answer."""
    name: str
    pattern: re.Pattern
    reply: str
    handover: bool = False
    book: bool = False


@dataclass
class ClientConfig:
    id: str
    name: str
    assistant_name: str
    allowed_origins: list[str]
    handover_email: str
    booking_url: str
    color: str
    greeting: str
    starters: list[str]
    tone: str
    language_note: str
    knowledge: list[KnowledgeEntry]
    rules: list[Rule] = field(default_factory=list)
    unknown_reply: str = "Det er jeg ikke sikker på, og jeg vil hellere stille dig videre end gætte. Vil du skrive til en medarbejder?"

    def public(self) -> dict:
        """What the widget may see. Never include internal fields here."""
        return {
            "name": self.name,
            "assistantName": self.assistant_name,
            "color": self.color,
            "greeting": self.greeting,
            "starters": self.starters,
            "bookingUrl": self.booking_url,
        }

    def entry(self, entry_id: str) -> KnowledgeEntry | None:
        return next((e for e in self.knowledge if e.id == entry_id), None)


def load_client(client_id: str) -> ClientConfig:
    if not CLIENT_ID_RE.match(client_id):
        raise KeyError(client_id)
    folder = CLIENTS_DIR / client_id
    cfg_path, kb_path = folder / "config.yaml", folder / "knowledge.yaml"
    if not cfg_path.exists() or not kb_path.exists():
        raise KeyError(client_id)

    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    kb = yaml.safe_load(kb_path.read_text(encoding="utf-8")) or []

    knowledge = [
        KnowledgeEntry(
            id=str(e["id"]),
            title=str(e["title"]),
            text=str(e["text"]).strip(),
            keywords=str(e.get("keywords", "")),
            book=bool(e.get("book", False)),
        )
        for e in kb
    ]
    rules = [
        Rule(
            name=r["name"],
            pattern=re.compile(r["pattern"], re.IGNORECASE),
            reply=str(r["reply"]).strip(),
            handover=bool(r.get("handover", False)),
            book=bool(r.get("book", False)),
        )
        for r in cfg.get("rules", [])
    ]
    return ClientConfig(
        id=client_id,
        name=cfg["name"],
        assistant_name=cfg.get("assistant_name", f"{cfg['name']}s assistent"),
        allowed_origins=[o.rstrip("/") for o in cfg.get("allowed_origins", [])],
        handover_email=cfg.get("handover_email", ""),
        booking_url=cfg.get("booking_url", ""),
        color=cfg.get("color", "#A9673F"),
        greeting=str(cfg.get("greeting", "Hej! Hvad kan jeg hjælpe med?")).strip(),
        starters=list(cfg.get("starters", [])),
        tone=cfg.get("tone", "venlig, kort og konkret"),
        language_note=cfg.get("language_note", "Svar på samme sprog som kunden."),
        knowledge=knowledge,
        rules=rules,
        unknown_reply=str(cfg.get("unknown_reply", ClientConfig.unknown_reply)).strip(),
    )


_cache: dict[str, tuple[float, ClientConfig]] = {}


def get_client(client_id: str) -> ClientConfig:
    """Load a client, reloading automatically when its files change."""
    if not CLIENT_ID_RE.match(client_id):
        raise KeyError(client_id)
    folder = CLIENTS_DIR / client_id
    try:
        mtime = max(p.stat().st_mtime for p in folder.glob("*.yaml"))
    except (ValueError, FileNotFoundError):
        raise KeyError(client_id)
    cached = _cache.get(client_id)
    if cached and cached[0] == mtime:
        return cached[1]
    cfg = load_client(client_id)
    _cache[client_id] = (mtime, cfg)
    return cfg
