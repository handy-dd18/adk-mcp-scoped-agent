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

The tests start the mock services and the MCP server locally and check that users A and B never see each other's data or sessions, that tokens are not logged, and that basic token attacks are rejected. Stage 2 runs the same design on Google Cloud with Identity Platform, Agent Runtime, Cloud Run, Cloud KMS and Agent Gateway; results are in `stages/RESULTS.md`. Stage 4 (one real service) is a template.

## Local demo and Google Cloud

| | Local (stage 1) | Google Cloud (stage 2) |
|---|---|---|
| User token | HS256, shared secret (demo only) | Identity Platform ID token (RS256) |
| Downstream token | `auth.exchange_token` | `issuer`, signed with Cloud KMS (ES256, 60 s) |
| Sessions | in memory | Agent Runtime sessions |
| Agent -> MCP | not restricted | Cloud Run IAM, or Agent Gateway per tool |

With the shared secret, anyone who holds it can mint a token for any user. Do not use the local mode outside tests.

On Google Cloud the agent's own identity could read every user's sessions: separation between users is done by the relay and the app layer, not by IAM.
