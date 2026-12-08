# Results log

Fill one row per check. Keep it factual; it is the evidence for security review and for other service teams.

| Date | Stage | Check | Result (pass/fail) | Notes / evidence |
|---|---|---|---|---|
| 2026-12-08 | 1 | `pytest stages/stage1_local` | pass (19/19) | Python 3.13.3, google-adk 2.16.0, mcp 2.3.0 |
| 2026-12-08 | 1 | Parallel users on one Runner (3 users x 20 runs, 2 tools each, repeated 3 times) | pass | 180 runs, every result matched the signed-in user; fake model, local MCP server |
| 2026-12-08 | 1 | Compromised model (5 scripts, 1 run each) | pass | extra `user_id` / `sub` / `token` arguments: user-a's own data returned; unknown tools: ADK returned "no tool with that name"; 5 repeated calls: all succeeded (no rate limit) |
| | 2 | No long-lived keys | | |
| | 2 | Gateway blocks unlisted tool | | |
| 2026-12-08 | 3 | Local attack tests | pass (8/8) | same versions as stage 1 |
| | 3 | Stolen-token replay | | |
| | 3 | Egress restriction | | |
| | 4 | Contract test on real service | | |
