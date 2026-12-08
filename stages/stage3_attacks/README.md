# Stage 3: attack scenarios (assume the agent is compromised)

## Runs locally (`test_s3_attacks_local.py`)

Session-ID probing, forged signature, `alg=none`, scope widening during exchange,
replaying a downstream token to the gateway, token echoed in errors, calls without a token.

## Needs GCP / real components (manual checklist, record results in `../RESULTS.md`)

| Scenario | Expected |
|---|---|
| Stolen user token replayed from another workload | rejected (needs sender-constrained tokens: mTLS/DPoP) |
| Agent runtime calls a host that is not allowlisted | blocked at egress |
| Agent identity calls a service API directly | no user data |
| One agent processes many distinct users in a short time | alert or automatic block |
| Search logs, traces, session store for tokens and other users' data | none found |
| Compromised MCP server tries to mint a token for a user who has no active request | impossible (exchange requires that user's token) |
