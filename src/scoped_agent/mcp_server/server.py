"""MCP server. Holds NO standing credentials and NO user-id tool arguments.
Per request: read the caller's bearer token, exchange it for a narrow downstream token,
call the service API, return a minimized result."""
from __future__ import annotations

import os

import httpx
from mcp.server.mcpserver import Context, MCPServer

from ..auth import AUD_LEARN, AUD_SHOP, AuthError, bearer_from_header, exchange_token
from ..google_auth import acaller_headers


async def downstream_token(user_token: str, audience: str, scope: str, client_factory) -> str:
    """DOWNSTREAM_MODE: demo (HS256, local), passthrough (the ID token as is), issuer (narrow token)."""
    mode = os.environ.get("DOWNSTREAM_MODE", "demo")
    if mode == "demo":
        return exchange_token(user_token, audience, [scope])
    if mode == "passthrough":
        return user_token
    base = os.environ["ISSUER_URL"]
    async with client_factory(base_url=base, timeout=10.0) as c:
        r = await c.post(
            "/token",
            headers={"Authorization": f"Bearer {user_token}", **await acaller_headers(base)},
            json={"audience": audience, "scope": scope},
        )
    if r.status_code != 200:
        raise AuthError(f"issuer refused ({r.status_code})")
    return r.json()["access_token"]


def build_server(shop_base: str, learn_base: str, client_factory=httpx.AsyncClient) -> MCPServer:
    mcp = MCPServer("user-usage-mcp")

    async def _call(ctx: Context, base: str, path: str, aud: str, scope: str) -> dict:
        user_token = bearer_from_header(ctx.headers.get("authorization"))
        downstream = await downstream_token(user_token, aud, scope, client_factory)
        async with client_factory(base_url=base, timeout=5.0) as c:
            r = await c.get(path, headers={"Authorization": f"Bearer {downstream}", **await acaller_headers(base)})
        if r.status_code in (401, 403):
            raise AuthError(f"service refused ({r.status_code})")
        r.raise_for_status()
        return r.json()

    def _minimize(d: dict) -> dict:
        return {"registered": d.get("registered", False), "features_used": d.get("features_used", [])}

    @mcp.tool()
    async def get_my_shop_usage(ctx: Context) -> dict:
        """Whether the current user is registered to ShopService and which features they use."""
        try:
            return _minimize(await _call(ctx, shop_base, "/shop/me/usage", AUD_SHOP, "shop:usage.read"))
        except AuthError as e:
            return {"error": f"unauthorized: {e}"}

    @mcp.tool()
    async def get_my_learn_usage(ctx: Context) -> dict:
        """Whether the current user is registered to LearnService and which features they use."""
        try:
            return _minimize(await _call(ctx, learn_base, "/learn/me/usage", AUD_LEARN, "learn:usage.read"))
        except AuthError as e:
            return {"error": f"unauthorized: {e}"}

    return mcp


def build_http_app(host: str = "0.0.0.0"):
    server = build_server(
        os.environ.get("SHOP_BASE", "http://127.0.0.1:8802"),
        os.environ.get("LEARN_BASE", "http://127.0.0.1:8802"),
    )
    # With the default host the MCP library accepts only localhost in the Host header.
    return server.streamable_http_app(host=host, stateless_http=True)


if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("HOST", "127.0.0.1")
    uvicorn.run(build_http_app(host), host=host, port=int(os.environ.get("PORT", "8801")))
