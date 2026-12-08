#!/usr/bin/env bash
# Creates a throwaway project, links billing and enables the APIs. Billing starts when resources are created in it.
# The project id is written to .env (git-ignored). The default gcloud project is not changed.
set -euo pipefail
cd "$(dirname "$0")/../../.."
: "${BILLING_ACCOUNT:?}" "${ORG_ID:?}"
[ ! -e .env ] || { echo ".env already exists; remove it first"; exit 1; }
PROJECT_ID="scoped-agent-lab-$(openssl rand -hex 3)"
gcloud projects create "$PROJECT_ID" --name=scoped-agent-lab --organization="$ORG_ID"
printf 'PROJECT_ID=%s\nREGION=us-central1\n' "$PROJECT_ID" > .env
gcloud billing projects link "$PROJECT_ID" --billing-account="$BILLING_ACCOUNT"
gcloud services enable --project "$PROJECT_ID" \
  aiplatform.googleapis.com run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  identitytoolkit.googleapis.com cloudkms.googleapis.com iam.googleapis.com iamcredentials.googleapis.com \
  cloudresourcemanager.googleapis.com logging.googleapis.com cloudtrace.googleapis.com telemetry.googleapis.com \
  storage.googleapis.com
gcloud services enable --project "$PROJECT_ID" \
  compute.googleapis.com networksecurity.googleapis.com networkservices.googleapis.com iap.googleapis.com \
  agentregistry.googleapis.com agentidentity.googleapis.com
echo "created $PROJECT_ID"
