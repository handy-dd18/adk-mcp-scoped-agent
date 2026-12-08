#!/usr/bin/env bash
# gateway.sh create   gateway + dry-run authorization + MCP server in Agent Registry
# gateway.sh enforce  switch the policy to the enforcing extension
# gateway.sh dryrun   switch it back
# gateway.sh delete   remove everything created here
# Needs PROJECT_ID, REGION, PREFIX (.env) and MCP_URL (https://.../mcp) for create.
set -euo pipefail
cd "$(dirname "$0")/../../.."
set -a; . ./.env; set +a
GW=$PREFIX-gw; OUT=.lab/gw; mkdir -p $OUT
L="--location=$REGION --project=$PROJECT_ID"
PARENT=projects/$PROJECT_ID/locations/$REGION

policy() { # $1 = dryrun | enforced
  cat > $OUT/policy.yaml <<Y
name: $GW-iap
target:
  resources: ["$PARENT/agentGateways/$GW"]
policyProfile: REQUEST_AUTHZ
action: CUSTOM
customProvider:
  authzExtension:
    resources: ["$PARENT/authzExtensions/$GW-$1"]
Y
  gcloud network-security authz-policies import $GW-iap --source=$OUT/policy.yaml $L
}

case "$1" in
create)
  : "${MCP_URL:?}"
  cat > $OUT/gateway.yaml <<Y
name: $GW
protocols: [MCP]
googleManaged:
  governedAccessPath: AGENT_TO_ANYWHERE
registries: ["//agentregistry.googleapis.com/$PARENT"]
Y
  gcloud network-services agent-gateways import $GW --source=$OUT/gateway.yaml $L
  printf 'name: %s\nservice: iap.googleapis.com\nfailOpen: true\ntimeout: 1s\nmetadata:\n  iamEnforcementMode: "DRY_RUN"\n  iapPolicyVersion: "V1"\n' "$GW-dryrun" > $OUT/dryrun.yaml
  printf 'name: %s\nservice: iap.googleapis.com\nfailOpen: false\ntimeout: 1s\nmetadata:\n  iapPolicyVersion: "V1"\n' "$GW-enforced" > $OUT/enforced.yaml
  for m in dryrun enforced; do gcloud service-extensions authz-extensions import $GW-$m --source=$OUT/$m.yaml $L; done
  policy dryrun
  gcloud agent-registry services create $PREFIX-mcp $L --display-name="$PREFIX mcp" \
    --mcp-server-spec-type=tool-spec --mcp-server-spec-content=stages/stage2_gcp/gateway/toolspec.json \
    --interfaces=url=$MCP_URL,protocolBinding=JSONRPC
  ;;
enforce) policy enforced ;;
dryrun) policy dryrun ;;
delete)
  gcloud network-security authz-policies delete $GW-iap $L --quiet || true
  for m in dryrun enforced; do gcloud service-extensions authz-extensions delete $GW-$m $L --quiet || true; done
  gcloud network-services agent-gateways delete $GW $L --quiet || true
  gcloud agent-registry services delete $PREFIX-mcp $L --quiet || true
  ;;
*) sed -n 2,6p "$0"; exit 1 ;;
esac
