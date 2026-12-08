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
| | 2 | No long-lived keys | | |
| | 2 | Gateway blocks unlisted tool | | |
| 2026-12-08 | 3 | Local attack tests | pass (8/8) | same versions as stage 1 |
| | 3 | Stolen-token replay | | |
| | 3 | Egress restriction | | |
| | 4 | Contract test on real service | | |
