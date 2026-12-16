#!/usr/bin/env bash
# Release and maintenance helper for PropLens on ECS. Used by the deploy workflow, and by you.
#
#   ecs.sh deploy <image-uri>   register new task definitions, migrate the database, roll out the API
#   ecs.sh run <command...>     run a one-off command in a fresh API container, e.g.
#                               ecs.sh run python -m app.seed
#
# Reads these environment variables (the deploy workflow gets them from GitHub repository variables;
# locally, `eval "$(infra/scripts/env-from-terraform.sh)"` sets them from Terraform outputs):
#   ECS_CLUSTER ECS_API_SERVICE ECS_API_TASK_FAMILY ECS_WORKER_TASK_FAMILY ECS_SUBNETS ECS_SECURITY_GROUP
set -euo pipefail

: "${ECS_CLUSTER:?}" "${ECS_API_SERVICE:?}" "${ECS_API_TASK_FAMILY:?}" "${ECS_WORKER_TASK_FAMILY:?}"
: "${ECS_SUBNETS:?}" "${ECS_SECURITY_GROUP:?}"

log() { printf '\n==> %s\n' "$*" >&2; }

# Copy the newest revision of a task family, swap in a new image, register it. Prints the new ARN.
# Starting from the newest revision means settings Terraform changed are carried into every release.
register_revision() {
  local family=$1 image=$2
  aws ecs describe-task-definition --task-definition "$family" --query taskDefinition --output json |
    jq --arg image "$image" '
      del(.taskDefinitionArn, .revision, .status, .requiresAttributes, .compatibilities,
          .registeredAt, .registeredBy, .deregisteredAt)
      | .containerDefinitions[0].image = $image' >/tmp/taskdef-"$family".json
  aws ecs register-task-definition --cli-input-json file:///tmp/taskdef-"$family".json \
    --query taskDefinition.taskDefinitionArn --output text
}

# Run a task to completion with a command override and fail unless it exits 0.
run_task() {
  local task_def=$1
  shift
  local command_json overrides task_arn exit_code
  command_json=$(jq -cn '$ARGS.positional' --args "$@")
  overrides=$(jq -cn --argjson cmd "$command_json" '{containerOverrides: [{name: "api", command: $cmd}]}')
  task_arn=$(aws ecs run-task \
    --cluster "$ECS_CLUSTER" \
    --task-definition "$task_def" \
    --launch-type FARGATE \
    --started-by "ecs.sh" \
    --network-configuration "awsvpcConfiguration={subnets=[$ECS_SUBNETS],securityGroups=[$ECS_SECURITY_GROUP],assignPublicIp=ENABLED}" \
    --overrides "$overrides" \
    --query 'tasks[0].taskArn' --output text)
  log "Started $task_arn: $*"
  aws ecs wait tasks-stopped --cluster "$ECS_CLUSTER" --tasks "$task_arn"
  exit_code=$(aws ecs describe-tasks --cluster "$ECS_CLUSTER" --tasks "$task_arn" \
    --query 'tasks[0].containers[0].exitCode' --output text)
  if [ "$exit_code" != "0" ]; then
    local reason
    reason=$(aws ecs describe-tasks --cluster "$ECS_CLUSTER" --tasks "$task_arn" \
      --query 'tasks[0].stoppedReason' --output text)
    echo "Task failed (exit code $exit_code): $reason" >&2
    echo "Logs: CloudWatch log group ${ECS_LOG_GROUP:-/ecs/proplens-prod}, stream api/api/${task_arn##*/}" >&2
    return 1
  fi
  log "Finished: $*"
}

# Blue/green rollouts include a bake period, so follow the service deployment ECS created for this
# release (instead of the 10-minute services-stable waiter) until it succeeds or rolls back.
wait_for_rollout() {
  local since=$1 deadline=$((SECONDS + 1800)) status=""
  while ((SECONDS < deadline)); do
    status=$(aws ecs list-service-deployments --cluster "$ECS_CLUSTER" --service "$ECS_API_SERVICE" \
      --created-at "after=$since" --query 'serviceDeployments[0].status' --output text)
    case "$status" in
      SUCCESSFUL) log "Rollout complete"; return 0 ;;
      ROLLBACK_*|STOPPED|STOP_REQUESTED)
        echo "Rollout did not succeed ($status). ECS keeps or restores the previous version." >&2
        aws ecs describe-services --cluster "$ECS_CLUSTER" --services "$ECS_API_SERVICE" \
          --query 'services[0].events[0:5].message' --output text >&2
        return 1 ;;
      *) echo "  rollout: $status" >&2; sleep 20 ;;
    esac
  done
  echo "Timed out waiting for the rollout." >&2
  return 1
}

cmd=${1:-}
shift || true
case "$cmd" in
  deploy)
    image=${1:?usage: ecs.sh deploy <image-uri>}
    log "Registering task definitions for $image"
    api_td=$(register_revision "$ECS_API_TASK_FAMILY" "$image")
    worker_td=$(register_revision "$ECS_WORKER_TASK_FAMILY" "$image")
    echo "API: $api_td" >&2
    echo "Worker: $worker_td (the alerts schedule always runs the newest revision)" >&2

    log "Migrating the database before any new code serves traffic"
    run_task "$api_td" alembic upgrade head

    log "Blue/green rollout of the API"
    started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    aws ecs update-service --cluster "$ECS_CLUSTER" --service "$ECS_API_SERVICE" \
      --task-definition "$api_td" --query 'service.serviceName' --output text >/dev/null
    wait_for_rollout "$started"
    ;;
  run)
    [ $# -gt 0 ] || { echo "usage: ecs.sh run <command...>" >&2; exit 2; }
    run_task "$ECS_API_TASK_FAMILY" "$@"
    ;;
  *)
    sed -n '2,12p' "$0"
    exit 2
    ;;
esac
