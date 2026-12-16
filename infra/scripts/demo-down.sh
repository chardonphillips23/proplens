#!/usr/bin/env bash
# Removes the whole PropLens app from AWS so it stops costing money (10-15 minutes).
# The state bucket, alerts email and budget from the bootstrap stack stay; they're free or pennies.
#
#   infra/scripts/demo-down.sh
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
PROD="$ROOT/infra/terraform/envs/prod"
PIDFILE="$ROOT/.demo-timer.pid"
step() { printf '\n\033[1m==> %s\033[0m (%s)\n' "$*" "$(date +%H:%M)"; }
cd "$ROOT" # gh finds the GitHub repository from this folder

# Run by hand: cancel the automatic teardown timer so it doesn't run a second time.
if [ "${1:-}" != "--from-timer" ]; then
  [ -f "$PIDFILE" ] && kill "$(cat "$PIDFILE")" 2>/dev/null || true
  pkill -f "demo-down.sh' --from-timer" 2>/dev/null || true
fi
rm -f "$PIDFILE"

ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
terraform -chdir="$PROD" init -input=false -reconfigure -backend-config="bucket=proplens-tfstate-$ACCOUNT" >/dev/null

if [ -z "$(terraform -chdir="$PROD" state list 2>/dev/null)" ]; then
  echo "Nothing is running. You're not being charged for PropLens."
  exit 0
fi

step "Stopping GitHub deploys to a stack that's about to disappear"
for name in AWS_DEPLOY_ROLE_ARN AWS_PREVIEW_ROLE_ARN; do
  gh variable delete "$name" >/dev/null 2>&1 || true
done

step "Allowing deletion (database protection off, no final snapshot, empty the image registry)"
terraform -chdir="$PROD" apply -input=false -auto-approve -var allow_teardown=true -var api_desired_count=0 \
  -var "anthropic_key_parameter_name=$(terraform -chdir="$PROD" output -raw anthropic_key_parameter_name 2>/dev/null || true)" >/dev/null

step "Deleting everything (10-15 minutes)"
terraform -chdir="$PROD" destroy -input=false -auto-approve -var allow_teardown=true -var api_desired_count=0

step "Done. PropLens is off and no longer billing."
