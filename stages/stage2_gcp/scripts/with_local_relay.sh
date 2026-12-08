#!/usr/bin/env bash
# Run a command against a relay on this machine that points at the agent behind Agent Gateway.
set -euo pipefail
cd "$(dirname "$0")/../../.."
set -a; . ./.env; set +a
export USER_PREFIX=$PREFIX- ENGINE_URL="https://$REGION-aiplatform.googleapis.com/v1/$(cat .lab/engine-gw)"
.venv/bin/python -c "
import uvicorn
from scoped_agent.main import build
uvicorn.run(build('relay'), host='127.0.0.1', port=8899, log_level='warning')" > .lab/relay-local.log 2>&1 &
trap "kill $! 2>/dev/null" EXIT
sleep 5
RELAY_URL=http://127.0.0.1:8899 "$@"
