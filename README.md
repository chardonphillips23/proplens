# PropLens

**Find it, compare it, run the numbers.** Map-based home search with comparable sales, an investment calculator and saved-search alerts.

> Portfolio project. All listing and sales data is generated sample data around Austin, TX.

**Status:** All 4 stages built. Backend API, React frontend, and AWS infrastructure as code with automated blue/green deploys.

## What works today
- Draw any shape on the map (or search the visible map area) and see the homes inside it as price pins and cards
- Filters for price, bedrooms and bathrooms, three sort orders and pages, all kept in the URL so searches can be shared
- An investment calculator per home: monthly payment, cash flow, cap rate and cash-on-cash return, with editable assumptions
- One-click demo sign-in for reviewers (no password shared in the website code)
- Comparable-sales verdict for each listing ("4% below nearby sales")
- Accounts with secure sign-in, and saved searches only their owner can see
- A background job that emails new matching homes for each saved search, never twice
- **Deal Scout, an autonomous AI agent** (Claude): every day, and on demand, it searches each saved area, checks comps and rental returns through the app's own tools, and emails a ranked "top deals" memo. Runs in free mock mode without an API key
- Health check for monitoring, and interactive API docs at `/docs`
- Runs on AWS: CloudFront + S3 website, ECS Fargate API with blue/green releases and automatic rollback, RDS PostgreSQL, all defined in Terraform
- Every push to `main` deploys itself after CI; every pull request gets its own preview link

## Run it locally
Needs Docker Desktop.

```bash
cp .env.example .env          # then set JWT_SECRET and DEMO_PASSWORD
docker compose up --build     # database, API and alert worker
docker compose run --rm api python -m app.seed   # load sample data + demo account
```

Open <http://localhost:8000/docs> to try every endpoint.

Then start the website (needs Node.js 20+):

```bash
cd web
npm install
npm run dev      # http://localhost:5173
```

## Run the tests
```bash
docker compose up -d db
cd api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest          # 55 tests against a real PostGIS database
ruff check .    # lint

cd ../web
npm test           # 13 unit tests (investment math, shareable URLs)
npm run lint       # oxlint
npm run typecheck  # TypeScript
npm run build      # production build
```

## Tech stack
| Layer | Choice |
|---|---|
| API | Python 3.12, FastAPI, SQLAlchemy 2, Alembic |
| Database | PostgreSQL 16 + PostGIS 3.4 |
| Auth | argon2 password hashing, JWT access tokens, login rate limiting |
| AI agent | Claude Messages API with tool use, hand-written agent loop, code-enforced guardrails, mock model for tests |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Query, MapLibre GL with free OpenFreeMap tiles |
| Tests | pytest against real PostGIS, Vitest, GitHub Actions CI |
| Containers | Multi-stage Docker image running as a non-root user, ARM64 on AWS |
| Cloud | AWS: CloudFront, S3, ALB, ECS Fargate, RDS, ECR, Secrets Manager, EventBridge Scheduler, CloudWatch, Budgets |
| Infra as code | Terraform (modules + prod environment), checkov security scan in CI |
| Delivery | GitHub Actions with OIDC (no stored AWS keys), migrations before rollout, Trivy image scan, PR previews |

## Architecture
```
Browser ──HTTPS──> CloudFront ──/──────────> S3 (React build, private)
                       │
                       └──/api/*──> ALB ──> ECS Fargate API (blue/green) ──TLS──> RDS PostgreSQL + PostGIS
                                                 ▲                                 (no internet route)
                    EventBridge Scheduler ──> worker task (every 15 min): alerts + Deal Scout AI agent ──> Claude API, SES email
```

## Deploy to AWS
Demo mode: `infra/scripts/demo-up.sh --minutes 60` builds the whole stack (~30 minutes), prints the link, and tears itself down when time is up. About $0.07/hour while running. Details: [`docs/DEPLOY.md`](docs/DEPLOY.md).

## Docs
- `docs/adr/` — architecture decisions and why they were made
- `CLAUDE.md` — project rules for AI coding assistants
