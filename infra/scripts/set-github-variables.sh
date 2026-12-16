#!/usr/bin/env bash
# Copies the prod stack's outputs into GitHub repository variables, so the deploy and preview
# workflows know where to deploy. None of these values are secrets (no keys: GitHub signs in with OIDC).
#   infra/scripts/set-github-variables.sh
set -euo pipefail
cd "$(dirname "$0")/../terraform/envs/prod"
repo=$(terraform output -raw github_repository 2>/dev/null || echo "chardonphillips23/proplens")
terraform output -json github_variables | jq -r 'to_entries[] | "\(.key)\t\(.value)"' |
  while IFS=$'\t' read -r name value; do
    gh variable set "$name" --repo "$repo" --body "$value"
    echo "set $name"
  done
