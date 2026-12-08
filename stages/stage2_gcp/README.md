# Stage 2: GCP test project

Goal: confirm the design works on managed identity and gateway enforcement, in a project separate from production.
Nothing in this folder was executed when the sample was built; treat the scripts as templates.

## Steps

1. Create a throwaway project with `scripts/create_project.sh` (set `BILLING_ACCOUNT` and `ORG_ID`). Use mock services and test users only.
2. Deploy the MCP server to Cloud Run with `scripts/deploy_mcp.sh` (unauthenticated access is off).
3. Deploy the agent to Agent Runtime with an agent identity, and register the MCP server in Agent Registry.
4. Put Agent Gateway in front of the MCP server in dry-run mode, then switch to enforced mode.
   Follow Google's current codelabs ("Secure AI Agent MCP Tools with Agent Gateway",
   "Governing agentic workloads with Agent Gateway") for the exact commands; they change faster than this repo.
5. Replace the demo HS256 tokens with IdP-issued tokens and IdP-side token exchange.

## Pass criteria

| Check | How | Pass |
|---|---|---|
| No long-lived keys | `scripts/check_no_sa_keys.sh` | PASS printed |
| Unlisted MCP/tool is blocked | call it from the agent in dry-run, then enforced mode | logged in dry-run, denied when enforced |
| Agent identity alone gets nothing | call the service API with the agent's own token | no user data returned |
| Egress is restricted | from the agent runtime, call a non-allowlisted host | blocked |
| Per-user isolation still holds | run `stages/stage1_local` tests against the deployed endpoints (point `MCP_URL` at it) | all pass |
