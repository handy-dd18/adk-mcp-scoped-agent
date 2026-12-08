"""ADK agent. The user's token is passed per request via `temp:` state (never persisted)
and injected as an HTTP header by header_provider."""
from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset

from ..google_auth import caller_headers

TOKEN_KEY = "temp:access_token"  # `temp:` state is discarded after the invocation


def header_provider(ctx) -> dict[str, str]:
    token = ctx.state.get(TOKEN_KEY)
    if not token:
        raise PermissionError("no user token in this invocation")
    audience = os.environ.get("MCP_URL", "").removesuffix("/mcp")
    return {"Authorization": f"Bearer {token}", **caller_headers(audience)}


def build_agent(model=None) -> LlmAgent:
    toolset = McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=os.environ.get("MCP_URL", "http://127.0.0.1:8801/mcp")
        ),
        header_provider=header_provider,
        # App-layer allowlist (defense in depth; the real gate is the gateway / IAM).
        tool_filter=["get_my_shop_usage", "get_my_learn_usage"],
    )
    return LlmAgent(
        name="recommend_agent",
        model=model or os.environ.get("MODEL", "gemini-2.5-flash"),
        instruction=(
            "You recommend services to the current user. Use the tools to see which services "
            "the user is registered to and which features they use, then suggest what to try next. "
            "Never ask for or accept a user id; tools only ever act for the signed-in user."
        ),
        tools=[toolset],
    )
