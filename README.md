# Support Agent API

Backend API for an AI-assisted customer support agent built with FastAPI, PostgreSQL (`pgvector`), Redis, and Google Gemini.

Live in production as **Etu**, the AI support assistant at [etudya.com/etu](https://etudya.com/etu).

## Features

- **Tool-Using Agent Loop & Structured Decisions:** Runs a multi-turn Gemini function-calling loop over a typed `ToolRegistry` (`search_knowledge_base`, `get_my_tickets`) with `ANY` mode and forced `submit_decision` finalization (`AgentDecision` schema) to enforce conversation states (`ACTIVE`, `WAITING_CONFIRMATION`, `RESOLVED`, `ESCALATED`), auto-create support tickets on low confidence or explicit handoff, and prevent duplicate tickets.
- **Hybrid RAG Search (RRF):** Combines `pgvector` cosine similarity and PostgreSQL Turkish full-text search (`to_tsvector` / `ts_rank_cd`) via Reciprocal Rank Fusion in a single SQL query.
- **Paragraph-Aware Chunking & Ingestion:** `POST /documents/ingest` splits documents along paragraph boundaries (with overlap fallback for long paragraphs), generates Gemini embeddings, and stores chunks with search vectors.
- **Observability:** Persists per-message `token_usage` (accumulated across tool rounds), `latency_ms`, and `confidence_score`.
- **Protection:** Async Redis per-IP rate limiting (fail-open, `X-Forwarded-For` aware, `429` + `Retry-After`) and timing-safe `X-Admin-Key` authentication for admin endpoints.

## Stack

- **API:** FastAPI, Pydantic v2, Uvicorn
- **Database:** PostgreSQL 17 (`pgvector`), SQLAlchemy 2.0 (async / `asyncpg`), Alembic
- **Cache & Rate Limiting:** Redis (`redis.asyncio`)
- **AI:** Google Gemini (`google-genai`)
- **Security:** Argon2 password hashing (`pwdlib`), `X-Admin-Key` (`secrets.compare_digest`)
- **Tests:** Pytest, `pytest-asyncio`, HTTPX

## Project Structure

```text
app/
├── core/           # Config, async DB, Redis client, rate limiter, admin auth, password hashing
├── models/         # SQLAlchemy ORM models and enums
├── repositories/   # Data access (users, knowledge + hybrid RRF search, conversations, tickets)
├── schemas/        # Pydantic request/response and AgentDecision schemas
├── services/       # Agent, LLM, embedding, chunking, knowledge, conversation, ticket, user services
├── tools/          # Typed ToolRegistry and built-in read tools (knowledge base search, user tickets)
├── routers/v1/     # Versioned REST endpoints
├── errors.py       # Domain exception types
└── main.py         # FastAPI app and /health (DB + Redis)
alembic/            # Database migrations
tests/              # Unit and API tests (tools/agent loop, chunking, auth, rate limit, escalation)
```

## Local Setup

1. Copy the environment file and add your `GEMINI_API_KEY` and `ADMIN_API_KEY`:
   ```bash
   cp .env.example .env
   ```

2. Start PostgreSQL (`pgvector`) and Redis:
   ```bash
   docker compose up -d
   ```

3. Install dependencies and run migrations:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate   # macOS/Linux: source .venv/bin/activate
   pip install -r requirements.txt
   alembic upgrade head
   ```

4. Start the API:
   ```bash
   uvicorn app.main:app --reload
   ```

- Docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/health`

## Running Tests

```bash
pytest -v
```

## License

MIT
