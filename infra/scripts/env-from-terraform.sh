#!/usr/bin/env bash
# Prints `export NAME=value` lines from the prod stack's outputs, for use with ecs.sh locally:
#   eval "$(infra/scripts/env-from-terraform.sh)"
set -euo pipefail
cd "$(dirname "$0")/../terraform/envs/prod"
terraform output -json github_variables | jq -r 'to_entries[] | "export \(.key)=\(.value | @sh)"'
