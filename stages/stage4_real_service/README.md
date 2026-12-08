# Stage 4: one real service, test users only

1. Ask the service team four things: which existing API returns the user's own info, whether it accepts tokens from the shared IdP, whether read-only calls from the MCP are allowed (with a rate estimate), and who reviews security.
2. Fill in `adapter_template.py` for that service.
3. Create two test users with different data. Never use real customers.
4. Run `contract_test_template.py` against the test environment.

## Pass criteria
- No code change was needed on the service side.
- Two test users never see each other's data, including after interleaved requests.
- Latency, error behavior and the service's own logs are recorded in `../RESULTS.md`.
