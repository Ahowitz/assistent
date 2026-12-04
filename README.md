# Kundeassistent

A reusable kit for building safe, Danish-speaking AI customer assistants for small businesses.
One server serves many clients; each client is a folder of plain text files, and the assistant is
added to their website with one line of code.

```html
<script src="https://YOUR-SERVER/widget.js" data-client="CLIENT-ID" defer></script>
```

## What's included

| Part | Where | What it does |
| --- | --- | --- |
| Server | `app/` | FastAPI app: chat, handover, per-client config, logs |
| Widget | `static/widget.js` | Chat bubble for any website (WordPress, Shopify, Wix, ...) |
| Client files | `clients/<id>/` | `config.yaml` (branding, rules, domains), `knowledge.yaml` (the only facts it may use), `test_questions.csv` |
| Test runner | `scripts/run_tests.py` | Runs the client's test questions and writes a report you can show them |
| Monthly report | `scripts/monthly_report.py` | Top questions, unanswered questions, handovers |
| New client | `scripts/new_client.py` | Creates a client folder from the template |
| Website import | `scripts/import_website.py` | Drafts a knowledge base from the client's site (review by hand) |

## Safety built in

- **Answers only from the client's knowledge.** Every answer must cite a knowledge entry; answers without one are replaced by a handover.
- **No invented numbers.** If the model writes a price, time or phone number that is not in the cited entry, the source text is shown instead.
- **Rules before the model.** Per-client regex rules give fixed replies (e.g. no health advice, acute symptoms → 112, never ask for CPR).
- **AI disclosure** (EU AI Act Article 50) shown in the chat at all times.
- **Privacy.** CPR numbers, emails and phone numbers are masked before logging; logs are deleted after `LOG_RETENTION_DAYS` (default 90).
- **Domain lock.** Only websites listed in `allowed_origins` can use a client's assistant. Rate limiting per visitor.
- **Works without AI.** If the model is down or not configured, it answers by keyword search over the knowledge base.

## Run it on your Mac

You need Python 3.11+ (`python3 --version`).

```bash
cd kundeassistent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # leave LLM_PROVIDER=none to start
uvicorn app.main:app --reload
```

Open http://localhost:8000/demo.html and try the chat in the corner.

Run the checks:

```bash
pytest -q                                   # automated tests (no API key needed)
python -m scripts.run_tests lindegaarden    # the client's 50 test questions -> data/reports/
python -m scripts.monthly_report lindegaarden
```

## Connect a language model

Edit `.env`. For client work, choose a provider with **EU hosting and a data processing agreement**.

```bash
LLM_PROVIDER=openai                       # any OpenAI-compatible API
LLM_BASE_URL=https://api.mistral.ai/v1    # e.g. Mistral (EU)
LLM_API_KEY=...
LLM_MODEL=mistral-small-latest
```

Azure OpenAI (EU region) and a self-hosted vLLM server work the same way; see `.env.example`.
`LLM_PROVIDER=anthropic` uses the Anthropic API. Run `python -m scripts.run_tests lindegaarden`
after every change of model; the score should stay at 100%.

## Add a new client

```bash
python -m scripts.new_client bager-hansen "Bager Hansen" https://www.bagerhansen.dk
python -m scripts.import_website https://www.bagerhansen.dk bager-hansen   # optional draft
```

1. Fill in `clients/bager-hansen/config.yaml`: handover email, booking link, colour, greeting, starters, rules.
2. Write `knowledge.yaml`: one short entry per topic, with keywords customers might use. Copy good entries from `knowledge_draft.yaml` if you imported.
3. Write ~50 real questions in `test_questions.csv` and run `python -m scripts.run_tests bager-hansen` until it passes.
4. Send the client the test report for approval, then give them (or their web agency) the script line.

Client files reload automatically; no restart needed.

## Put it online

Any host that runs Docker in an EU region works (e.g. a small VPS or a container service).

```bash
docker compose up -d --build
```

- Put it behind HTTPS on your own domain, e.g. `assistent.ditfirma.dk` (most hosts do this for you, or use Caddy as a reverse proxy).
- Set `SMTP_*` in `.env` so handovers are emailed to the client. Without it they go to `data/handovers.log`.
- Back up the `data/` folder if you need the logs for reports. Clients' files live in `clients/`; keep them in a private Git repository.
- Schedule the monthly report (cron) and send it to each client.

## Before the first paying client

- Written approval for your side business from your employer.
- A data processing agreement (databehandleraftale) with each client, and one with your model and hosting providers.
- Liability limits in your contract; the assistant should never promise anything the knowledge base does not say.
- Update the client's privacy notice to mention the chat assistant.

## Limits worth knowing

- The keyword fallback is simple: it is a safety net, not a replacement for the model.
- Rate limiting is in memory, so it resets on restart and is per server instance. Fine for one small server.
- For a client with hundreds of pages, replace `retrieval.py` with embeddings/vector search.
