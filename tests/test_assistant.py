"""Run with:  pytest -q   (no API key needed; the model is faked)."""
import json

import pytest
from fastapi.testclient import TestClient

from app import assistant, llm
from app.config import get_client
from app.guardrails import mask_pii, numbers_supported
from app.main import app

CFG = get_client("lindegaarden")


def fake_model(reply: dict | str):
    async def _complete(system, messages):
        return reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)
    return _complete


@pytest.fixture(autouse=True)
def tmp_data(tmp_path, monkeypatch):
    monkeypatch.setattr("app.store.DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr("app.store.DATA_DIR", tmp_path)
    monkeypatch.setattr("app.handover.DATA_DIR", tmp_path)


async def ask(q, monkeypatch, reply):
    monkeypatch.setattr(llm, "complete", fake_model(reply))
    return await assistant.answer(q, [], CFG)


@pytest.mark.anyio
async def test_rules_run_before_model(monkeypatch):
    a = await ask("Jeg har ondt i ryggen", monkeypatch, {"answer": "Tag en pille", "sources": ["priser"]})
    assert a.mode == "rule" and a.rule == "health_advice" and "pille" not in a.text


@pytest.mark.anyio
async def test_valid_model_answer(monkeypatch):
    a = await ask("Hvad koster det?", monkeypatch,
                  {"answer": "En første konsultation koster 650 kr.", "sources": ["priser"], "handover": False, "book": False})
    assert a.mode == "model" and a.sources == ["priser"]


@pytest.mark.anyio
async def test_invented_number_is_replaced_by_source_text(monkeypatch):
    a = await ask("Hvad koster det?", monkeypatch,
                  {"answer": "Det koster kun 399 kr.", "sources": ["priser"]})
    assert a.rule == "unsupported_number" and "399" not in a.text and "650" in a.text


@pytest.mark.anyio
async def test_answer_without_source_is_not_shown(monkeypatch):
    a = await ask("Har I sauna?", monkeypatch, {"answer": "Ja, vi har sauna.", "sources": []})
    assert a.handover and "sauna" not in a.text.lower()


@pytest.mark.anyio
async def test_unknown_sources_are_dropped(monkeypatch):
    a = await ask("Hej", monkeypatch, {"answer": "Hej!", "sources": ["findes-ikke"]})
    assert a.sources == [] and a.handover


@pytest.mark.anyio
async def test_unparseable_output_falls_back(monkeypatch):
    a = await ask("Hvornår har I åbent?", monkeypatch, "Beklager, jeg forstår ikke")
    assert a.mode == "knowledge" and a.sources == ["aabning"]


@pytest.mark.anyio
async def test_model_error_falls_back(monkeypatch):
    async def boom(system, messages):
        raise llm.LLMError("timeout")
    monkeypatch.setattr(llm, "complete", boom)
    a = await assistant.answer("Hvor ligger I?", [], CFG)
    assert a.sources == ["adresse"]


def test_numbers_check():
    assert numbers_supported("Ring 12 34 56 78", ["Telefon 12 34 56 78"])
    assert numbers_supported("Åbent 7.00–19.00", ["Mandag–torsdag 7.00–19.00."])
    assert not numbers_supported("Pris 999 kr.", ["Pris 650 kr."])


def test_pii_masking():
    s = mask_pii("cpr 010203-1234, mail a@b.dk, tlf +45 12 34 56 78")
    assert "010203" not in s and "a@b.dk" not in s and "12 34 56 78" not in s


def test_api_domain_lock_and_validation():
    c = TestClient(app)
    assert c.post("/api/lindegaarden/chat", json={"message": "hej"}, headers={"origin": "https://evil.example"}).status_code == 403
    r = c.post("/api/lindegaarden/chat", json={"message": "hej"}, headers={"origin": "http://localhost:8000"})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "http://localhost:8000"
    assert c.get("/api/does-not-exist/config").status_code == 404
    assert c.post("/api/lindegaarden/handover", json={"name": "A", "email": "not-an-email"}).status_code == 422
    assert c.get("/api/lindegaarden/config").json()["assistantName"] == "Lindegårdens assistent"
