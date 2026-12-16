# PropLens — project guide for AI coding assistants

PropLens is a map-based home search with comps and an investment calculator. It is a portfolio project: code quality, tests and clear explanations matter as much as features.

## Stack
- **API:** Python 3.12, FastAPI, SQLAlchemy 2 (sync), Alembic, GeoAlchemy2, psycopg 3
- **Database:** PostgreSQL 16 + PostGIS 3.4
- **Auth:** argon2 password hashing, JWT access tokens (HS256)
- **Frontend (Stage 3):** React + TypeScript + Vite + Tailwind + MapLibre GL
- **Infra (Stage 4):** Docker, Terraform on AWS (ECS Fargate, RDS, S3 + CloudFront, Secrets Manager, CloudWatch)

## Layout
- `api/app/` — FastAPI app. `routers/` = HTTP layer only, `services/` = business logic, `models.py` = tables, `schemas.py` = request/response models.
- `api/app/agents/` — Deal Scout AI agent: `deal_scout.py` (tools, loop, guardrails), `llm.py` (Claude and mock clients).
- `api/alembic/` — migrations. Never change the database by hand.
- `api/tests/` — pytest. Tests run against a real PostGIS database.
- `web/src/` — React app. `lib/` = API client, money math, URL state (unit-tested); `components/` = UI; `auth/` = sign-in state.
- `infra/terraform/` — `bootstrap/` (state bucket), `modules/` (network, database, ecr, app, web, github_oidc, monitoring), `envs/prod/`.
- `infra/scripts/ecs.sh` — release (`deploy <image>`) and one-off commands (`run <cmd>`) on ECS.
- `.github/workflows/` — `ci.yml`, `deploy.yml` (after CI on main), `preview.yml` (per-PR website).
- `docs/adr/` — architecture decision records. `docs/DEPLOY.md` — AWS runbook.

## Commands
- Run everything: `docker compose up --build`
- Load sample data: `docker compose run --rm api python -m app.seed`
- Run tests: `cd api && pytest`
- Lint: `cd api && ruff check .`
- New migration: `cd api && alembic revision -m "describe change"`
- Website: `cd web && npm run dev` (then `npm test`, `npm run lint`, `npm run typecheck`, `npm run build`)
- Infra checks: `cd infra/terraform && terraform fmt -recursive -check && checkov -d . --framework terraform`
- Never run `terraform apply` or `destroy` for the user; show the plan and let them run it.

## Rules
1. Business logic lives in `services/`, never in routers.
2. Every new route gets a test, including at least one failure case.
3. All config comes from environment variables via `app/config.py`. No secrets in code.
4. Geographic data uses SRID 4326 (longitude, latitude). Distances use `geography` casts so they are in meters.
5. Never use real listing data scraped from websites. Use `app/seed.py` sample data.
6. Keep functions small and typed. Explain *why* in comments, not *what*.
7. Agents only touch data through tools that call `services/`; guardrails live in code, not prompts. Tests never call a paid AI API (use MockClient or a scripted client).
8. Work in phases. Finish and test one stage before starting the next.
