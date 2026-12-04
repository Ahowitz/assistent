"""Language model providers. Swap provider with environment variables, no code changes.

- openai:    any OpenAI-compatible Chat Completions API (OpenAI, Azure OpenAI v1 endpoint,
             Mistral, a self-hosted vLLM server, ...). Set LLM_BASE_URL, LLM_API_KEY, LLM_MODEL.
- anthropic: Anthropic Messages API. Set LLM_API_KEY, LLM_MODEL (and LLM_BASE_URL for a proxy).
- none:      no model; the server answers from the knowledge base only (good for tests/demos).
"""
from __future__ import annotations

import httpx

from .config import settings


class LLMError(RuntimeError):
    pass


async def complete(system: str, messages: list[dict]) -> str:
    s = settings()
    provider = s.llm_provider.lower()
    if provider == "none":
        raise LLMError("no provider configured")
    if not s.llm_api_key or not s.llm_model:
        raise LLMError("LLM_API_KEY and LLM_MODEL must be set")

    async with httpx.AsyncClient(timeout=s.llm_timeout) as http:
        if provider == "openai":
            r = await http.post(
                f"{s.llm_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {s.llm_api_key}", "api-key": s.llm_api_key},
                json={
                    "model": s.llm_model,
                    "temperature": 0.2,
                    "max_tokens": 500,
                    "messages": [{"role": "system", "content": system}, *messages],
                },
            )
            if r.status_code >= 400:
                raise LLMError(f"{r.status_code}: {r.text[:300]}")
            return r.json()["choices"][0]["message"]["content"]

        if provider == "anthropic":
            base = s.llm_base_url if "anthropic" in s.llm_base_url else "https://api.anthropic.com"
            r = await http.post(
                f"{base.rstrip('/')}/v1/messages",
                headers={"x-api-key": s.llm_api_key, "anthropic-version": "2023-06-01"},
                json={
                    "model": s.llm_model,
                    "max_tokens": 500,
                    "temperature": 0.2,
                    "system": system,
                    "messages": messages,
                },
            )
            if r.status_code >= 400:
                raise LLMError(f"{r.status_code}: {r.text[:300]}")
            return "".join(b.get("text", "") for b in r.json().get("content", []))

    raise LLMError(f"unknown provider {provider!r}")
