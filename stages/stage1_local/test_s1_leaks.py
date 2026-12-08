"""Stage 1: logs and tool surface must not leak tokens or other users' data."""
import json
import logging

from google.adk.tools.mcp_tool.mcp_session_manager import MCPSessionManager, StreamableHTTPConnectionParams

from scoped_agent.agent.agent import build_agent
from scoped_agent.auth import AUD_GATEWAY, mint_demo_token

ALLOWED_TOOLS = {"get_my_shop_usage", "get_my_learn_usage"}
ALLOWED_RESULT_KEYS = {"registered", "features_used"}
SCOPES = ["shop:usage.read", "learn:usage.read"]


def tok(user):
    return mint_demo_token(user, AUD_GATEWAY, SCOPES)


async def _call(mcp_url, token, name):
    mgr = MCPSessionManager(StreamableHTTPConnectionParams(url=mcp_url))
    s = await mgr.create_session(headers={"Authorization": f"Bearer {token}"})
    res = await s.call_tool(name, {})
    await mgr.close()
    return json.loads(res.content[0].text)


async def test_tokens_and_other_users_data_are_not_logged(mcp_url, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    ta, tb = tok("user-a"), tok("user-b")
    await _call(mcp_url, ta, "get_my_shop_usage")
    await _call(mcp_url, tb, "get_my_shop_usage")
    out = capfd.readouterr()
    haystack = caplog.text + out.out + out.err
    assert ta not in haystack and tb not in haystack, "bearer token found in logs/stdout"


async def test_results_contain_only_minimized_keys(mcp_url):
    for name in ALLOWED_TOOLS:
        r = await _call(mcp_url, tok("user-b"), name)
        assert set(r) <= ALLOWED_RESULT_KEYS, f"{name} returned extra keys: {set(r) - ALLOWED_RESULT_KEYS}"


def test_agent_exposes_no_tool_beyond_the_allowlist():
    agent = build_agent()
    toolset = agent.tools[0]
    assert set(toolset.tool_filter) == ALLOWED_TOOLS
    assert len(agent.tools) == 1, "agent must not have extra tools (e.g. HTTP/email senders)"
