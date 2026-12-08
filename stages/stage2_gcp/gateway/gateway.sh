#!/usr/bin/env bash
# gateway.sh create   gateway + dry-run authorization + MCP server in Agent Registry
# gateway.sh enforce  switch the policy to the enforcing extension
# gateway.sh dryrun   switch it back
# gateway.sh endpoints        register the Google APIs the agent needs and let the agent reach them
# gateway.sh allow-mcp TOOL   let the agent call one tool of the MCP server (plus initialize and tools/list)
# gateway.sh allow-mcp all    let the agent call every tool
# gateway.sh revoke-mcp       remove every grant on the MCP server
# gateway.sh delete   remove everything created here
# Needs PROJECT_ID, REGION, PREFIX (.env), MCP_URL (https://.../mcp) for create, .lab/gw-principal for grants.
set -euo pipefail
cd "$(dirname "$0")/../../.."
set -a; . ./.env; set +a
GW=$PREFIX-gw; OUT=.lab/gw; mkdir -p $OUT
L="--location=$REGION --project=$PROJECT_ID"
PARENT=projects/$PROJECT_ID/locations/$REGION

APIS="$REGION-aiplatform.mtls aiplatform.mtls iamcredentials.mtls cloudresourcemanager.mtls telemetry.mtls logging.mtls"
IAP="--resource-type=agent-registry --region=$REGION --project=$PROJECT_ID"

registry_id() { # $1 = endpoints | mcp-servers, $2 = display name
  gcloud agent-registry $1 list $L --format=json | python3 -c '
import json, sys
print(next((x["name"].split("/")[-1] for x in json.load(sys.stdin) if x.get("displayName") == sys.argv[1]), ""))' "$2"
}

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
endpoints)
  for a in $APIS; do
    n=$PREFIX-ep-${a//./-}
    gcloud agent-registry services describe $n $L >/dev/null 2>&1 || gcloud agent-registry services create $n $L \
      --display-name="$n" --endpoint-spec-type=no-spec --interfaces=url=https://$a.googleapis.com,protocolBinding=HTTP_JSON
  done
  sleep 10
  for a in $APIS; do
    id=$(registry_id endpoints "$PREFIX-ep-${a//./-}")
    [ -n "$id" ] || { echo "not in the registry: $a"; exit 1; }
    gcloud iap web add-iam-policy-binding $IAP --endpoint="$id" --member="$(cat .lab/gw-principal)" --role=roles/iap.egressor --condition=None >/dev/null
    echo "allowed: $a"
  done
  ;;
allow-mcp)
  id=$(registry_id mcp-servers "$PREFIX mcp"); [ -n "$id" ]
  if [ "$2" = all ]; then
    gcloud iap web add-iam-policy-binding $IAP --mcp-server="$id" --member="$(cat .lab/gw-principal)" --role=roles/iap.egressor --condition=None
  else
    printf 'title: one-tool\nexpression: "api.getAttribute(\x27iap.googleapis.com/mcp.toolName\x27, \x27\x27) in [\x27\x27, \x27%s\x27]"\n' "$2" > $OUT/condition.yaml
    gcloud iap web add-iam-policy-binding $IAP --mcp-server="$id" --member="$(cat .lab/gw-principal)" --role=roles/iap.egressor --condition-from-file=$OUT/condition.yaml
  fi
  ;;
revoke-mcp)
  id=$(registry_id mcp-servers "$PREFIX mcp"); [ -n "$id" ]
  echo '{"bindings": []}' > $OUT/empty.json
  gcloud iap web set-iam-policy $OUT/empty.json $IAP --mcp-server="$id"
  ;;
enforce) policy enforced ;;
dryrun) policy dryrun ;;
delete)
  gcloud network-security authz-policies delete $GW-iap $L --quiet || true
  for m in dryrun enforced; do gcloud service-extensions authz-extensions delete $GW-$m $L --quiet || true; done
  gcloud network-services agent-gateways delete $GW $L --quiet || true
  for n in $PREFIX-mcp $(for a in $APIS; do echo $PREFIX-ep-${a//./-}; done); do
    gcloud agent-registry services delete $n $L --quiet || true
  done
  ;;
*) sed -n 2,10p "$0"; exit 1 ;;
esac
