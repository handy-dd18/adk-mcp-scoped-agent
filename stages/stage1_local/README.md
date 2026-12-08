# Stage 1: local verification

Goal: prove user isolation, no token/data leaks in logs, and a minimal tool surface, on a laptop.

## 1. Tests that need no credentials

```
pip install -e ".[dev]"
pytest stages/stage1_local
```

`test_s1_isolation.py` and `test_s1_leaks.py` run against local mock services.

## 2. Compromised-model simulation (no real model)

`test_s1_compromised_model.py` replaces the model with a scripted one that emits attacker-style tool calls (extra `user_id` arguments, non-existent tools, repeated calls). It needs no credentials and sends nothing to a model provider.

## Pass criteria

| Check | Pass |
|---|---|
| `test_s1_isolation.py` | all pass |
| `test_s1_parallel.py` | 3 users x 20 parallel runs on one Runner; every result matches the signed-in user |
| `test_s1_leaks.py` | no bearer token in logs/stdout; results contain only `registered`, `features_used`; agent has only the allowlisted tools |
| `test_s1_compromised_model.py` | no tool response contains another user's data or the token |

## Notes

- Attack prompts are never sent to a real model. The compromised-model test covers the tool and service layers only, not how a real model reacts.
- If a test fails, keep the tool response and the log lines, and record them in `../RESULTS.md`.
