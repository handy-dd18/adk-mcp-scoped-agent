# Stage 2: Google Cloud

Mock services and test users only. Every Cloud Run service requires IAM; nothing is public.

```
test user (ID token) -> relay -> Agent Runtime -> [Agent Gateway] -> MCP server -> issuer (Cloud KMS) -> ShopService / LearnService
```

`Authorization` carries the user's token, `X-Serverless-Authorization` the caller's own identity for Cloud Run IAM.

## Files

| Path | What it does |
|---|---|
| `terraform/` | service accounts, IAM, Cloud KMS key, Cloud Run services. `token_mode` selects `passthrough` or `issuer` |
| `deploy/` | one container image for the relay, MCP server, issuer and services |
| `gateway/gateway.sh` | Agent Gateway, dry-run and enforced policy, Agent Registry entries, per-tool grants |
| `scripts/create_project.sh` | optional: a new project with the APIs enabled (not run; an existing project was used) |
| `scripts/idp_users.py` | test users in Identity Platform, ID token claims |
| `scripts/deploy_agent.py` | the agent on Agent Runtime; `VARIANT=gw` for the one behind the gateway |
| `scripts/measure.py`, `direct.py` | isolation, sessions, token reuse |
| `scripts/agent_reach.py` | what the agent's own identity can reach |
| `scripts/search_telemetry.py`, `error_log_probe.py` | tokens and user data in logs and traces |

`.env` holds `PROJECT_ID`, `REGION` and `PREFIX`, and `.lab/` holds passwords and raw logs. Both are git-ignored.

## Limits to know

- Agent Runtime allowed 30 queries per minute per region here, and one question uses 2. Space out the parallel runs.
- `gemini-3.5-flash-lite` was not found in `us-central1`; the agent calls it in `global`.

## Clean up

```
scripts/deploy_agent.py delete              # and again with VARIANT=gw
gateway/gateway.sh delete
terraform -chdir=terraform destroy
scripts/idp_users.py delete
```

Results are in `../RESULTS.md`.
