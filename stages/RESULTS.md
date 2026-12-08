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
| | 2 | No long-lived keys | | |
| | 2 | Gateway blocks unlisted tool | | |
| 2026-12-08 | 3 | Local attack tests | pass (8/8) | same versions as stage 1 |
| | 3 | Stolen-token replay | | |
| | 3 | Egress restriction | | |
| | 4 | Contract test on real service | | |
