#!/usr/bin/env bash
# Stores your Anthropic API key in AWS so the Deal Scout agent can use Claude. Run once (or again to
# replace the key). You type the key at a hidden prompt; it goes to SSM Parameter Store as an
# encrypted SecureString (free), never into this repo, Terraform state, or GitHub.
#   infra/scripts/set-anthropic-key.sh
# To go back to the free mock agent: aws ssm delete-parameter --name /proplens/anthropic-api-key
set -euo pipefail
NAME=/proplens/anthropic-api-key

read -rsp "Paste your Anthropic API key (input hidden), then press Enter: " key
echo
case "$key" in
  sk-ant-*) ;;
  *) echo "That doesn't look like an Anthropic key (they start with sk-ant-)." >&2; exit 1 ;;
esac

# Pass the key in a private temporary file rather than on the command line, where other
# processes could see it.
umask 077
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
jq -n --arg name "$NAME" --arg value "$key" \
  '{Name: $name, Value: $value, Type: "SecureString", Overwrite: true, Description: "PropLens Deal Scout (Claude API)"}' >"$tmp"
aws ssm put-parameter --cli-input-json "file://$tmp" >/dev/null
echo "Saved to $NAME. The next demo-up.sh run gives Deal Scout access to Claude."
