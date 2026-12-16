# ADR 0005: Deal Scout, an autonomous AI agent

**Status:** Accepted

## Context
Every portfolio app gets at least one autonomous AI agent. For PropLens the most useful job is the one an investor does by hand: go through the homes in an area, check each against nearby sales, run the rental numbers, and shortlist the best few.

## Decision
- **A tool-using agent loop, written directly against the Claude Messages API** (no agent framework). The model gets a goal and four tools that call PropLens's own code: `search_saved_area`, `get_comps`, `analyze_investment` and `submit_deal_memo`. It chooses the order, can call several tools per turn, and ends by submitting a structured memo. Writing the loop by hand keeps every guardrail visible and testable.
- **Autonomous on a schedule**, plus on demand. The background worker revisits every saved search once a day and emails the memo. "Run now" in the app starts a run in the background and returns at once (`202 Accepted`); the page polls for the memo, so a slow model never hits the 30-second CloudFront/ALB timeouts.
- **Same math as the website.** `services/finance.py` ports the calculator formulas exactly (checked against the web version), so the memo and the calculator never disagree.
- **Guardrails, enforced in code rather than in the prompt:**
  - The agent only sees one saved search's area; it can't look up or pick a home it didn't find there. Invented ids are rejected and the error goes back to the model so it can correct itself.
  - At most 8 model turns and 60k tokens per run; one nudge if it answers without submitting, then it stops.
  - A daily token budget across the whole app, and 3 manual runs per account per day.
  - The memo is validated and size-limited before it's saved or emailed. Tool results are labelled as data, not instructions (prompt-injection hygiene).
  - Every run is recorded, failed ones included, with steps and token counts: the audit trail.
- **Provider switch.** `AGENT_PROVIDER=auto` uses Claude when `ANTHROPIC_API_KEY` is set, otherwise a deterministic **mock model** that follows the same tool protocol. Tests and CI always use the mock or scripted models, so they're free and repeatable.
- **Key handling on AWS.** The key lives in SSM Parameter Store as a SecureString (free), created by `set-anthropic-key.sh` from a hidden prompt. ECS injects it at task start. It never appears in code, Terraform state, task definitions or GitHub.

## Consequences
- With a key, each run costs a few cents with the default small model (`claude-haiku-5-5`, configurable), capped by the daily budget.
- Without a key the feature still works end to end for demos, with rule-based picks clearly labelled as a mock run.
- The same pattern (tools over the app's own services, hand-written loop, code-enforced guardrails, mock model for tests) is the template for the agents in the other portfolio apps.
