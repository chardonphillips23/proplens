# PropLens

**Find it, compare it, run the numbers.** Map-based home search with comparable sales, an investment calculator and saved-search alerts.

> Portfolio project. All listing and sales data is generated sample data around Austin, TX.

**Status:** Stage 2 of 4 complete. Backend API built and tested. Frontend (Stage 3) and AWS deployment (Stage 4) are next.

## What works today
- Search homes inside any drawn area, with price, bedroom, bathroom and size filters, sorting and pages
- Comparable-sales verdict for each listing ("4% below nearby sales")
- Accounts with secure sign-in, and saved searches only their owner can see
- A background job that emails new matching homes for each saved search, never twice
- Health check for monitoring, and interactive API docs at `/docs`

## Run it locally
Needs Docker Desktop.

```bash
cp .env.example .env          # then set JWT_SECRET and DEMO_PASSWORD
docker compose up --build     # database, API and alert worker
docker compose run --rm api python -m app.seed   # load sample data + demo account
```

Open <http://localhost:8000/docs> to try every endpoint.

## Run the tests
```bash
docker compose up -d db
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest          # 31 tests against a real PostGIS database
ruff check .    # lint
```

## Tech stack
| Layer | Choice |
|---|---|
| API | Python 3.12, FastAPI, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 16 + PostGIS 3.4 |
| Auth | argon2 password hashing, JWT access tokens, login rate limiting |
| Tests | pytest against real PostGIS, GitHub Actions CI |
| Containers | Multi-stage Docker image running as a non-root user |

## Docs
- `docs/adr/` — architecture decisions and why they were made
- `CLAUDE.md` — project rules for AI coding assistants
