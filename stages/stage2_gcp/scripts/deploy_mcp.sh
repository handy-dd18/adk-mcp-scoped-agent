#!/usr/bin/env bash
# TEMPLATE (not run in the original build). Run from the repo root in a SEPARATE test project.
set -euo pipefail
: "${PROJECT_ID:?}" "${REGION:?}" "${SHOP_BASE:?}" "${LEARN_BASE:?}"
cp stages/stage2_gcp/deploy/Dockerfile.mcp Dockerfile
gcloud run deploy user-usage-mcp \
  --project "$PROJECT_ID" --region "$REGION" --source . \
  --no-allow-unauthenticated \
  --set-env-vars "SHOP_BASE=${SHOP_BASE},LEARN_BASE=${LEARN_BASE}"
rm -f Dockerfile
