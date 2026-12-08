"""MCP server. Holds NO standing credentials and NO user-id tool arguments.
Per request: read the caller's bearer token, exchange it for a narrow downstream token,
call the service API, return a minimized result."""
from __future__ import annotations

import httpx
from mcp.server.mcpserver import Context, MCPServer

from ..auth import AUD_LEARN, AUD_SHOP, AuthError, bearer_from_header, exchange_token


def build_server(shop_base: str, learn_base: str, client_factory=httpx.AsyncClient) -> MCPServer:
    mcp = MCPServer("user-usage-mcp")

    async def _call(ctx: Context, base: str, path: str, aud: str, scope: str) -> dict:
        user_token = bearer_from_header(ctx.headers.get("authorization"))
        downstream = exchange_token(user_token, aud, [scope])
        async with client_factory(base_url=base, timeout=5.0) as c:
            r = await c.get(path, headers={"Authorization": f"Bearer {downstream}"})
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


if __name__ == "__main__":
    import os

    import uvicorn

    server = build_server(
        os.environ.get("SHOP_BASE", "http://127.0.0.1:8802"),
        os.environ.get("LEARN_BASE", "http://127.0.0.1:8802"),
    )
    uvicorn.run(
        server.streamable_http_app(),
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8801")),
    )
