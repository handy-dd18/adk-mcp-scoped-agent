"""Cloud Run entry point. ROLE selects which service this container runs."""
import os

import uvicorn


def build(role: str):
    if role == "mcp":
        from .mcp_server.server import build_http_app

        return build_http_app()
    if role == "service":
        from .services.mock_services import build_app

        return build_app()
    if role == "issuer":
        from .issuer.server import build_app

        return build_app()
    if role == "relay":
        from .relay.server import build_app

        return build_app(os.environ["ENGINE_URL"])
    raise SystemExit(f"unknown ROLE: {role}")


if __name__ == "__main__":
    uvicorn.run(build(os.environ["ROLE"]), host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
