"""Template: adapter for ONE real service, using its EXISTING 'my account' API.
Copy into src/scoped_agent/mcp_server/ and wire it as a tool. Keep the rules:
- call with the user's exchanged token only; no standing credentials
- keep the response in memory only; never log it
- return only the minimized fields below; drop everything else immediately
"""
import httpx

SERVICE_BASE = "https://REPLACE-ME.example.invalid"
MY_ACCOUNT_PATH = "/REPLACE/me"          # the existing endpoint the service's own app uses


def minimize(raw: dict) -> dict:
    """Map the service's real response to the sample contract. Adjust per service."""
    return {
        "registered": bool(raw.get("REPLACE_registered_field")),
        "features_used": list(raw.get("REPLACE_features_field", [])),
    }


async def fetch_usage(downstream_token: str) -> dict:
    async with httpx.AsyncClient(base_url=SERVICE_BASE, timeout=5.0) as c:
        r = await c.get(MY_ACCOUNT_PATH, headers={"Authorization": f"Bearer {downstream_token}"})
    r.raise_for_status()
    return minimize(r.json())
