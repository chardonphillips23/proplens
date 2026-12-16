#!/usr/bin/env bash
# Builds the whole PropLens stack on AWS for a demo, then tears it down automatically.
#
#   infra/scripts/demo-up.sh              # live for 60 minutes, then demo-down.sh runs by itself
#   infra/scripts/demo-up.sh --minutes 30
#   infra/scripts/demo-up.sh --no-timer   # stays up until you run demo-down.sh yourself
#
# Takes about 25-35 minutes before the link works (database and CloudFront are the slow parts).
# Billing runs from the first resource until demo-down.sh finishes: roughly $0.07 per hour.
#
# Needs: aws (signed in), terraform 1.11+, gh (signed in), jq, and
#        infra/terraform/bootstrap/terraform.tfvars with your alert_email (first run only).
set -euo pipefail

MINUTES=60
TIMER=1
while [ $# -gt 0 ]; do
  case "$1" in
    --minutes) MINUTES=$2; shift 2 ;;
    --no-timer) TIMER=0; shift ;;
    *) sed -n '2,13p' "$0"; exit 2 ;;
  esac
done

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
TF="$ROOT/infra/terraform"
PROD="$TF/envs/prod"
SCRIPTS="$ROOT/infra/scripts"
step() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
cd "$ROOT" # gh finds the GitHub repository from this folder

step "Checking tools and sign-ins"
for tool in aws terraform gh jq curl; do
  command -v "$tool" >/dev/null || { echo "Missing $tool. Install with: brew install awscli hashicorp/tap/terraform gh jq" >&2; exit 1; }
done
ACCOUNT=$(aws sts get-caller-identity --query Account --output text) || { echo "AWS CLI isn't signed in (run aws configure)." >&2; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "GitHub CLI isn't signed in (run gh auth login)." >&2; exit 1; }
BUCKET="proplens-tfstate-$ACCOUNT"
echo "AWS account $ACCOUNT"

if ! aws s3api head-bucket --bucket "$BUCKET" >/dev/null 2>&1; then
  step "First run: creating the state bucket, alerts email and budget (kept between demos, free)"
  [ -f "$TF/bootstrap/terraform.tfvars" ] || {
    echo "Create infra/terraform/bootstrap/terraform.tfvars from terraform.tfvars.example first (your alert email)." >&2
    exit 1
  }
  terraform -chdir="$TF/bootstrap" init -input=false
  terraform -chdir="$TF/bootstrap" apply -input=false -auto-approve
  echo "Check your inbox and click the AWS confirmation link, or reminders and alarms won't reach you."
fi

terraform -chdir="$PROD" init -input=false -reconfigure -backend-config="bucket=$BUCKET" >/dev/null

# Deal Scout AI agent: use Claude if the API key parameter exists (set-anthropic-key.sh), else mock mode.
KEY_PARAM=/proplens/anthropic-api-key
if [ "$(aws ssm describe-parameters --parameter-filters "Key=Name,Values=$KEY_PARAM" --query 'length(Parameters)' --output text)" = "1" ]; then
  AGENT_VARS=(-var "anthropic_key_parameter_name=$KEY_PARAM")
  echo "Deal Scout AI agent: Claude (API key found)"
else
  AGENT_VARS=()
  echo "Deal Scout AI agent: free mock mode (run infra/scripts/set-anthropic-key.sh to use Claude)"
fi

step "Creating the AWS stack (10-20 minutes; billing starts now)"
terraform -chdir="$PROD" apply -input=false -auto-approve -var api_desired_count=0 ${AGENT_VARS[@]+"${AGENT_VARS[@]}"}

step "Pointing GitHub Actions at the new stack"
"$SCRIPTS/set-github-variables.sh" >/dev/null
echo "Repository variables updated."

step "Building and releasing the API through GitHub Actions (5-10 minutes)"
gh workflow run deploy.yml --ref main -f smoke_test=false
sleep 8
RUN_ID=$(gh run list --workflow deploy.yml --event workflow_dispatch --limit 1 --json databaseId -q '.[0].databaseId')
gh run watch "$RUN_ID" --exit-status --interval 20

step "Starting the API"
terraform -chdir="$PROD" apply -input=false -auto-approve -var api_desired_count=1 ${AGENT_VARS[@]+"${AGENT_VARS[@]}"} >/dev/null

step "Loading sample homes and the demo account"
eval "$("$SCRIPTS/env-from-terraform.sh")"
"$SCRIPTS/ecs.sh" run python -m app.seed

SITE_URL=$(terraform -chdir="$PROD" output -raw site_url)
step "Waiting for the site to answer"
for _ in $(seq 1 40); do
  if curl -fsS "$SITE_URL/api/health" >/dev/null 2>&1; then break; fi
  sleep 15
done
curl -fsS "$SITE_URL/api/health" >/dev/null || { echo "The API didn't come up. Check: aws logs tail /ecs/proplens-prod --since 15m" >&2; exit 1; }

if [ "$TIMER" = 1 ]; then
  # caffeinate keeps the Mac from idle-sleeping until teardown. Closing the lid still sleeps it,
  # which pauses the timer; the still-running reminder email is the backstop.
  nohup caffeinate -i bash -c "sleep $((MINUTES * 60)); '$SCRIPTS/demo-down.sh' --from-timer" \
    >"$ROOT/demo-down.log" 2>&1 &
  echo $! >"$ROOT/.demo-timer.pid"
  ENDS=$(date -v+"${MINUTES}"M +%H:%M 2>/dev/null || date -d "+$MINUTES min" +%H:%M)
fi

printf '\n\033[1mPropLens is live:\033[0m %s\n' "$SITE_URL"
echo "API docs:          $SITE_URL/api/docs"
echo "Demo sign-in:      click \"Use demo account\" on the site"
echo "AI agent:          Saved searches -> Deal Scout -> Run now"
if [ "$TIMER" = 1 ]; then
  echo "Automatic teardown at $ENDS ($MINUTES minutes). Keep the Mac awake with the lid open until then."
  echo "Teardown log:      $ROOT/demo-down.log"
  echo "Finish early:      infra/scripts/demo-down.sh"
else
  echo "No timer. Remove it with: infra/scripts/demo-down.sh"
fi
