#!/usr/bin/env bash
# Monk Technologies - deploy Project 2 (Ticket Triage) to AWS Bedrock AgentCore.
# Compatible with bedrock-agentcore-starter-toolkit >= 0.3.
# Agent names must use underscores (hyphens are rejected by the CLI).

set -euo pipefail

export AGENTCORE_SUPPRESS_RECOMMENDATION=1

bold() { printf "\033[1m%s\033[0m\n" "$*"; }

if [[ -f .env ]]; then
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
fi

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

bold "Monk Technologies - deploy $NAME to AWS Bedrock AgentCore"
echo "  region=$REGION  entrypoint=$ENTRYPOINT"
echo

bold "1. Configure"
run_agentcore configure \
    --name "$NAME" \
    --entrypoint "$ENTRYPOINT" \
    --deployment-type container \
    --disable-memory \
    --idle-timeout 600 \
    --region "$REGION" \
    --non-interactive

bold "2. Deploy"
run_agentcore deploy --agent "$NAME"

bold "Done."
echo "Check status with: uv run agentcore status --agent $NAME"
