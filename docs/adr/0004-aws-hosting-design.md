# ADR 0004: AWS hosting design ("lean ECS")

**Status:** Accepted (Stage 4)

## Context
PropLens needs a public URL for reviewers, on AWS, built with Terraform, for about $50–60 a month or less. It runs on a new AWS Free-plan account with $100–200 of credits, so every always-on resource matters. The design should still show the patterns a production team uses: containers, a load balancer, a private database, secrets management, zero-downtime releases and least-privilege CI.

## Decision
- **One origin through CloudFront.** CloudFront serves the React build from a private S3 bucket and forwards `/api/*` to an Application Load Balancer. The browser sees a single HTTPS origin, so there is no CORS, and a future move to httpOnly cookies (ADR 0003) needs no cross-site work.
- **API on ECS Fargate (ARM64/Graviton)**, 0.25 vCPU / 0.5 GB, one task. **ECS-native blue/green**: each release starts in a second target group, traffic shifts over, and ECS keeps the old tasks for a 5-minute bake. A 5xx alarm or failed health checks shift traffic straight back.
- **Alerts worker as a scheduled task** (EventBridge Scheduler, every 15 minutes) instead of an always-on container: roughly 80% cheaper for a job that runs for seconds.
- **RDS PostgreSQL 16 (db.t4g.micro, single-AZ, encrypted)** in subnets with no internet route; only the app's security group can reach it, and it refuses non-TLS connections.
- **No NAT gateway.** Tasks run in public subnets with a public IP so they can reach ECR, Secrets Manager, CloudWatch and SES. Their security group accepts traffic only from the load balancer, whose security group accepts only CloudFront's IP ranges, and whose listener forwards only requests carrying a secret header that CloudFront adds.
- **Secrets are write-only.** Terraform generates the database, JWT and demo passwords as ephemeral values and writes them with write-only arguments, so they never appear in the state file. ECS injects them from Secrets Manager at task start.
- **GitHub OIDC, two roles.** The deploy role is usable only by jobs in the `production` environment; the preview role only by pull-request runs, and only under `previews/` in the site bucket. No AWS keys are stored in GitHub.
- **Previews are website-only**: `/previews/pr-<n>/` on the same CloudFront distribution, against the production API. A per-PR API would cost about $10/month per open PR.

## Consequences
- **Run on demand, not 24/7.** `demo-up.sh` builds the stack for a demo and `demo-down.sh` deletes it on a timer. Things that should persist (state bucket, alert email topic, monthly budget) live in the bootstrap stack and cost nothing. An EventBridge schedule emails "still running" every 2 hours while the stack exists.
- Estimated cost while running, us-east-1: ALB ≈ $17 + its 2 public IPs ≈ $7; RDS ≈ $12 + storage ≈ $2.50; API task ≈ $7 + its public IP ≈ $3.70; worker ≈ $1; Secrets Manager $0.40; CloudWatch, ECR, S3, CloudFront ≈ $1–3. **≈ $50–55/month**, or less when torn down between interviews (`allow_teardown = true`, `terraform destroy`; rebuild takes ~15 minutes).
- CloudFront → ALB traffic is HTTP because there's no custom domain to put a certificate on. Viewers always use HTTPS. **Upgrade path:** register a domain, add ACM certificates, switch the origin to HTTPS-only.
- Single AZ database and one API task: a zone outage takes the app down. **Upgrade path:** Multi-AZ RDS, two tasks across zones (≈ +$20/month).
- The login rate limiter is in memory, which is correct for one task. With more tasks it would move to Redis or DynamoDB.
- Public-subnet tasks are a deliberate cost trade-off, documented in checkov skip comments. **Upgrade path:** private subnets plus a NAT gateway or VPC endpoints (≈ +$33/month for NAT).
