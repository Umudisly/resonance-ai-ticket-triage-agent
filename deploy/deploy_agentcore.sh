#!/usr/bin/env bash
# Deploy monk-ticket-triage to AWS Bedrock AgentCore (starter toolkit CLI).
# Compatible with bedrock-agentcore-starter-toolkit >= 0.3.
# Agent names must use underscores (hyphens are rejected by the CLI).
set -euo pipefail

export AGENTCORE_SUPPRESS_RECOMMENDATION=1

NAME="${AGENT_NAME:-monk_ticket_triage}"
ENTRYPOINT="${ENTRYPOINT:-deploy/agentcore_entrypoint.py}"
REGION="${AWS_REGION:-us-east-1}"

run_agentcore() {
  if command -v uv >/dev/null 2>&1; then
    uv run agentcore "$@"
  else
    agentcore "$@"
  fi
}

# Container deploy uses CodeBuild remotely (no local zip utility / arm64 docker needed).
# Disable AgentCore Memory — the bootcamp IAM user often lacks CreateMemory.
run_agentcore configure \
    --name "$NAME" \
    --entrypoint "$ENTRYPOINT" \
    --deployment-type container \
    --disable-memory \
    --idle-timeout 600 \
    --region "$REGION" \
    --non-interactive

run_agentcore deploy --agent "$NAME"
echo "Done. Check status with: uv run agentcore status --agent $NAME"
