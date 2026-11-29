# Support Agent API

Backend API for an AI-assisted customer support system built with FastAPI, PostgreSQL (`pgvector`), and Redis.

> **Status:** Work in progress. Core database models, repositories, user management, and knowledge base document endpoints are implemented; hybrid RAG retrieval, ticket workflows, and tests are next.

## Stack

- **API:** FastAPI, Pydantic v2, Uvicorn
- **Database:** PostgreSQL 17 (`pgvector`), SQLAlchemy 2.0 (async / `asyncpg`), Alembic
- **Cache:** Redis
- **Security:** Argon2 password hashing (`pwdlib`)
- **Infra:** Docker, Docker Compose

## Project Structure

```text
app/
├── core/           # Settings, async DB session, password hashing
├── models/         # SQLAlchemy models and enums
├── repositories/   # Data access (users, knowledge, conversations, tickets)
├── schemas/        # Pydantic request/response schemas
├── services/       # Business logic
├── routers/v1/     # Versioned API endpoints
├── errors.py       # Application exception types
└── main.py         # FastAPI app and health check
alembic/            # Database migrations
```

## Local Setup

1. Copy the environment file and adjust values as needed:
   ```bash
   cp .env.example .env
   ```

2. Start PostgreSQL (`pgvector`) and Redis:
   ```bash
   docker compose up -d
   ```

3. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

4. Run database migrations and start the server:
   ```bash
   alembic upgrade head
   uvicorn app.main:app --reload
   ```

API docs are available at `http://localhost:8000/docs` and the health check at `http://localhost:8000/health`.

## License

MIT
