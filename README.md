# adk-mcp-scoped-agent

Sample of an ADK agent that calls MCP tools **on behalf of one signed-in user**, without giving the agent or the MCP server access to all users' data. All services, users, and data here are mock.

## Two separate authorization axes

| Axis | Question | Where it is enforced |
|---|---|---|
| 1. Agent -> MCP | Which agent may call which MCP server / tool? | Agent identity + gateway/IAM (GCP), plus `tool_filter` in the app |
| 2. User data | Is only this user's data returned? | Each service API, using a user-delegated token |

## Flow

```
User -> (OIDC token, aud=mcp-gateway)
     -> Agent (ADK)         user_id taken from the verified token, token kept in `temp:` state
     -> MCP server          no standing credentials; exchanges the token for a 60s token
                            with a single audience and scope
     -> Service API         returns only the token subject's data
```

## Isolation rules implemented here

- `user_id` is derived from the verified token, never from client input (`session_guard.py`).
- Session ids are generated server-side; a client-supplied id is never auto-created, and ownership is checked on every call.
- The user's token is passed per invocation via `temp:` state, injected by `header_provider`, and is not persisted in session state or events.
- MCP tools accept no parameters, so the LLM cannot name another user.
- The MCP server mints a downstream token only for scopes the user granted (`auth.exchange_token`).
- Tool results are minimized (`registered`, `features_used`), not raw profiles.
- ADK keys MCP connections by request headers, so different users do not share an MCP session; this is covered by the interleaving test.

## Verify in stages

See `stages/README.md`. Stage 1 runs locally:

```
pip install -e ".[dev]"
pytest
```

The tests start the mock services and the MCP server locally and check that users A and B never see each other's data or sessions, that tokens are not logged, and that basic token attacks are rejected. Stages 2 to 4 (GCP, attacks that need real components, one real service) are templates and checklists.

## What is demo-only

- HS256 tokens signed with a shared secret. Use IdP-issued RS256/ES256 tokens (JWKS) and the IdP's token-exchange endpoint (RFC 8693), or Agent Identity auth manager (3-legged OAuth) on GCP.
- In-memory sessions. Use a persistent session service with the same `(app, user_id, session_id)` scoping.
- No gateway. On GCP, register the MCP server in Agent Registry and enforce per-tool access with Agent Gateway + IAM (start in dry-run mode).
- Logging: log hashed user id, session id, tool name and result size, not prompts or tool results.
