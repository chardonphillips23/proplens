# Running PropLens on AWS (demo mode)

PropLens is set up to run **only when you're demoing it**. One command builds everything, and it removes itself after the time you choose. While it's up it costs about **$0.07 an hour**. A one-hour demo, including build and teardown time, costs well under $1.

| | Time | What happens |
|---|---|---|
| `demo-up.sh` | 25–35 min | Creates the AWS stack, builds and releases the app through GitHub Actions, loads sample data, prints the link |
| Demo | 30 or 60 min | Live at `https://<something>.cloudfront.net` (new link each time) |
| `demo-down.sh` | 10–15 min | Runs by itself when the timer ends; deletes everything that costs money |

## One-time setup (Mac)
1. Tools: `brew install awscli jq gh hashicorp/tap/terraform` (Terraform must be 1.11 or newer).
2. AWS account: create it (Free plan) and **turn on MFA for the root user**. In IAM, create your own admin user (for example `cj-admin`, `AdministratorAccess` policy, MFA on) and an access key for the command line. Run `aws configure` and choose region `us-east-1`. Check with `aws sts get-caller-identity`.
3. GitHub CLI: `gh auth login` (you already did this for pushing).
4. Your alert email:
   ```bash
   cd "$HOME/Desktop/Web App Prop Lens with Autonomous A.I agent build for portfolio/proplens/infra/terraform/bootstrap"
   cp terraform.tfvars.example terraform.tfvars   # put your email in it
   ```
5. Optional, for the **Deal Scout AI agent** to use Claude instead of its free mock mode: get an API key at console.anthropic.com, then run `infra/scripts/set-anthropic-key.sh` and paste it at the hidden prompt. It's stored encrypted in AWS (SSM Parameter Store, free), never in a file.
6. The first `demo-up.sh` run creates the state bucket, the alerts email topic and a **$10/month budget**. These stay between demos and are free. **Click the AWS confirmation email** once.

## Every demo
```bash
cd "$HOME/Desktop/Web App Prop Lens with Autonomous A.I agent build for portfolio/proplens"
infra/scripts/demo-up.sh --minutes 60     # or --minutes 30
```
When it prints **"PropLens is live"**, open the link and click **Use demo account**. Keep the Mac awake with the lid open until the timer runs the teardown (the log is in `demo-down.log`).

Finished early? Run `infra/scripts/demo-down.sh`. It also cancels the timer.

## The safety nets
1. **The timer** runs `demo-down.sh` by itself after the chosen minutes.
2. **The reminder email**: every 2 hours that the app exists, AWS emails you "PropLens is still running". If the Mac went to sleep and the timer didn't fire, that's your cue to run `demo-down.sh`.
3. **The budget**: emails at $5 and $8 spent in a month, and if the month is forecast to pass $10.
4. **Check any time**: `infra/scripts/demo-down.sh` prints "Nothing is running" if the app is already off.

## While it's running
| What | Command |
|---|---|
| Watch API logs | `aws logs tail /ecs/proplens-prod --follow` |
| Run a one-off command | `eval "$(infra/scripts/env-from-terraform.sh)" && infra/scripts/ecs.sh run python -m app.seed --reset` |
| Ship a code change | `git push`: CI runs, then the Deploy workflow does a blue/green release |

Between demos, pushes still run CI. Deploy and preview skip themselves, because `demo-down.sh` removes the AWS settings from GitHub.

## If something goes wrong
- **`demo-up.sh` stopped partway:** fix the error and run it again (Terraform picks up where it left off), or run `demo-down.sh` to remove what was created.
- **Deploy run failed:** open it in the Actions tab. Migration and rollout errors include the ECS events and log location.
- **`EntityAlreadyExists` for the GitHub OIDC provider:** add `-var create_github_oidc_provider=false` to the `terraform apply` lines in `demo-up.sh`.
