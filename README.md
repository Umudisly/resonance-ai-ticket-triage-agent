# Monk Ticket Triage

Standalone Project 2 service for classifying support tickets, investigating context,
drafting responses, pausing for human approval, and recording approved sends.

## Local development

```bash
cp .env.example .env
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000` for the approval UI. With `MONK_MODEL=fake`, the complete
flow runs without cloud model credentials.

## API

- `GET /health` — readiness check
- `POST /ingest` — start ticket processing
- `GET /pending` — list tickets awaiting approval
- `POST /approve/{thread_id}` — approve, edit, or reject a draft

Deployment assets for Bedrock AgentCore and App Runner live in `deploy/`.
