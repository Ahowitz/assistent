"""HTTP API and static files.

  GET  /widget.js                    the embeddable chat widget
  GET  /api/{client}/config          public branding + greeting for the widget
  POST /api/{client}/chat            {"message", "history", "session"} -> answer
  POST /api/{client}/handover        {"name", "email", "message", "transcript"}
  GET  /health
"""
from __future__ import annotations

import logging
import re
import time
from collections import defaultdict, deque

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator

from . import assistant, handover, store
from .config import ROOT, ClientConfig, get_client, settings
from .guardrails import mask_pii

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
app = FastAPI(title="Kundeassistent", docs_url=None, redoc_url=None)
STATIC = ROOT / "static"

# ---------- helpers ----------

_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request, client_id: str):
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "?").split(",")[0].strip()
    key, now = f"{client_id}:{ip}", time.time()
    q = _hits[key]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= settings().rate_limit_per_minute:
        raise HTTPException(429, "For mange beskeder. Prøv igen om lidt.")
    q.append(now)


def client_or_404(client_id: str) -> ClientConfig:
    try:
        return get_client(client_id)
    except KeyError:
        raise HTTPException(404, "Ukendt kunde")


def origin_allowed(cfg: ClientConfig, origin: str | None) -> bool:
    if not origin:
        return True  # same-origin or server-to-server (tests, curl)
    origin = origin.rstrip("/")
    return origin in cfg.allowed_origins or "*" in cfg.allowed_origins


def cors(resp: Response, origin: str | None):
    if origin:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Vary"] = "Origin"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return resp


def guard(request: Request, client_id: str) -> tuple[ClientConfig, str | None]:
    cfg = client_or_404(client_id)
    origin = request.headers.get("origin")
    if not origin_allowed(cfg, origin):
        raise HTTPException(403, "Domænet har ikke adgang")
    return cfg, origin


# ---------- models ----------

class Turn(BaseModel):
    role: str
    text: str = Field(max_length=2000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = Field(default_factory=list, max_length=20)
    session: str = Field(default="", max_length=64)


class HandoverIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=200)
    message: str = Field(default="", max_length=3000)
    transcript: str = Field(default="", max_length=8000)

    @field_validator("name")
    @classmethod
    def one_line(cls, v: str) -> str:
        return re.sub(r"[\r\n]+", " ", v).strip()

    @field_validator("email")
    @classmethod
    def valid_email(cls, v: str) -> str:
        v = v.strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("Ugyldig e-mail")
        return v


# ---------- routes ----------

@app.on_event("startup")
def startup():
    removed = store.purge_old()
    logging.getLogger("store").info("Purged %d old messages", removed)


@app.get("/health")
def health():
    return {"ok": True, "provider": settings().llm_provider}


@app.get("/widget.js")
def widget():
    return FileResponse(STATIC / "widget.js", media_type="application/javascript",
                        headers={"Cache-Control": "public, max-age=300"})


@app.get("/demo.html")
def demo():
    return FileResponse(STATIC / "demo.html")


@app.options("/api/{client_id}/{path:path}")
def preflight(client_id: str, path: str, request: Request):
    cfg, origin = guard(request, client_id)
    return cors(Response(status_code=204), origin)


@app.get("/api/{client_id}/config")
def public_config(client_id: str, request: Request):
    cfg, origin = guard(request, client_id)
    return cors(JSONResponse(cfg.public()), origin)


@app.post("/api/{client_id}/chat")
async def chat(client_id: str, body: ChatIn, request: Request):
    cfg, origin = guard(request, client_id)
    rate_limit(request, client_id)
    result = await assistant.answer(body.message, [t.model_dump() for t in body.history], cfg)
    store.log_message(
        cfg.id, body.session, mask_pii(body.message), mask_pii(result.text),
        result.sources, result.mode, result.handover, result.rule,
    )
    return cors(JSONResponse(result.public(cfg)), origin)


@app.post("/api/{client_id}/handover")
def handover_route(client_id: str, body: HandoverIn, request: Request):
    cfg, origin = guard(request, client_id)
    rate_limit(request, client_id)
    try:
        delivered = handover.send(cfg, body.name, body.email, body.message, body.transcript)
    except Exception:
        logging.exception("Handover email failed")
        raise HTTPException(502, "Beskeden kunne ikke sendes. Ring eller skriv til os direkte.")
    store.log_handover(cfg.id, delivered)
    return cors(JSONResponse({"ok": True}), origin)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return cors(JSONResponse({"error": exc.detail}, status_code=exc.status_code), request.headers.get("origin"))
