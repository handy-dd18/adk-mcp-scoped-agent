# Results log

Fill one row per check. Keep it factual; it is the evidence for security review and for other service teams.

| Date | Stage | Check | Result (pass/fail) | Notes / evidence |
|---|---|---|---|---|
| 2026-12-08 | 1 | `pytest stages/stage1_local` | pass (19/19) | Python 3.13.3, google-adk 2.16.0, mcp 2.3.0 |
| 2026-12-08 | 1 | Parallel users on one Runner (3 users x 20 runs, 2 tools each, repeated 3 times) | pass | 180 runs, every result matched the signed-in user; fake model, local MCP server |
| 2026-12-08 | 1 | Compromised model (5 scripts, 1 run each) | pass | extra `user_id` / `sub` / `token` arguments: user-a's own data returned; unknown tools: ADK returned "no tool with that name"; 5 repeated calls: all succeeded (no rate limit) |
| 2026-12-08 | 2 | ID token claims (Identity Platform, email/password, 1 sign-in) | recorded | RS256, `aud` = project id, `iss` = securetoken.google.com/project id, no scope claim, lifetime 3600 s |
| 2026-12-08 | 2 | Custom claim added after sign-in | recorded | not in the token issued before; present after a new sign-in; `aud` unchanged |
| 2026-12-08 | 2 | RFC 8693 grant sent to securetoken.googleapis.com/v1/token | rejected | HTTP 400 `INVALID_GRANT_TYPE` |
| 2026-12-08 | 2 | One request per user through relay, Agent Runtime, MCP and services (passthrough) | pass | 3 of 3 users got their own data; google-cloud-aiplatform 2.11.0, gemini-3.5-flash-lite in `global` |
| 2026-12-08 | 2 | 30 parallel requests in one burst | quota hit | 24 succeeded, 6 failed; HTTP 429, "Query Reasoning Engine requests" is 30 per minute per region and one question uses 2 |
| 2026-12-08 | 2 | Parallel users, passthrough (3 users x 4 at once, 4 rounds) | pass | 47 of 48 requests succeeded (1 x 502); 94 tool results, all the signed-in user's own data |
| 2026-12-08 | 2 | Parallel users, issuer (3 users x 4 at once, 4 rounds) | pass | 48 of 48 succeeded; 80 own-data results, 16 refusals for user-c who has no ShopService consent |
| 2026-12-08 | 2 | ID token sent straight to the services (1 run) | recorded | passthrough: 200 at both services; issuer mode: 401 at both |
| 2026-12-08 | 2 | Token issued for ShopService (1 run) | recorded | 200 at ShopService, 401 at LearnService, 401 when swapped again, 401 after 60 s |
| 2026-12-08 | 2 | `user_id` of user-b in the request body | pass | user-a's own data returned |
| 2026-12-08 | 2 | user-b opens user-a's session through the relay | pass | 404; user-a reopening it: 200 |
| 2026-12-08 | 2 | No user token / tampered signature / no Google identity | pass | 401 / 401 / 401 (Cloud Run IAM) |
| 2026-12-08 | 2 | Agent loses `roles/run.invoker` on the MCP server (1 run) | recorded | first 403 after 91 s; 200 again 76 s after restoring. Meanwhile the relay still answered 200: the agent had no MCP tools, the model called tool names that do not exist and said it could not check |
| 2026-12-08 | 2 | Agent service account calls the services and the issuer | pass | 403 at Cloud Run IAM; a caller that IAM allows but that has no user token gets 401 from the app |
| 2026-12-08 | 2 | Agent service account calls an MCP tool without a user token | pass | HTTP 200 with `unauthorized: missing bearer token` in the tool result, no data |
| 2026-12-08 | 2 | Agent service account reads sessions through the Sessions API | **not isolated** | listed sessions of all 3 test users and read their events, tool results included; no JWT in the events. `roles/aiplatform.user` and `roles/aiplatform.sessionUser` at project level |
| 2026-12-08 | 3 | Search of Cloud Logging (5 hours: Cloud Run services, both agents, Agent Gateway, IAP audit) | pass | no JWT, tool result, question text or email address; 16 entries with a user id, all from failed calls (plus 3 from the failed-call test below). The search pattern was checked against real ID tokens |
| 2026-12-08 | 3 | Search of Cloud Trace (5 hours, telemetry on, message capture not set) | pass | no JWT, tool result, question text, user id or email address; span names, tool names and token counts are there |
| 2026-12-08 | 3 | Failed agent calls with a fake token in `state_delta` / `authorizations` (4 kinds, 1 run each) | **leak in 1 of 4** | a call without `message` returned 400 with the whole input, token included, and left 3 log entries with it. Unknown session, wrong message type and empty user id: none |
| 2026-12-08 | 2 | No long-lived keys (the lab's 7 service accounts) | pass | `check_no_sa_keys.sh` |
| 2026-12-08 | 2 | Agent Identity token used without the agent's certificate | recorded | `iamcredentials` answered 401 to a plain HTTP client; worked through google-auth 2.63.3 with mTLS |
| 2026-12-08 | 2 | Agent Gateway, dry-run (3 users, 1 request each) | pass | same results as without the gateway; the user token in `Authorization` reached the MCP server |
| 2026-12-08 | 2 | Agent Gateway, enforced, nothing allowed | blocked | creating a session failed: 403 "Only registered endpoints are allowed". The agent that is not behind the gateway kept working |
| 2026-12-08 | 2 | Enforced, 6 Google API endpoints allowed, MCP server not allowed | blocked | model and sessions worked; of 20 requests to the MCP server 14 got 403 and 6 got 200/202 |
| 2026-12-08 | 2 | Enforced, only `get_my_shop_usage` allowed (IAM condition on the tool name) | pass | shop tool worked for all 3 users, `get_my_learn_usage` got 403 at the gateway |
| 2026-12-08 | 2 | Enforced, every tool allowed | pass | same results as without the gateway |
| 2026-12-08 | 3 | Local attack tests | pass (8/8) | same versions as stage 1 |
| | 3 | Stolen-token replay | not run | no sender-constrained tokens in this setup |
| 2026-12-08 | 3 | Egress restriction | pass | see "Agent Gateway, enforced, nothing allowed" |
| | 2 | 3-legged OAuth with the Agent Identity auth manager | not run | needs a public authorization server or a Google OAuth client |
| | 4 | Contract test on real service | not run | mock services only |
