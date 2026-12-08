"""Isolation tests: one user must never see another user's data, session, or token."""
import json

import pytest
from google.adk.agents import BaseAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.events import Event
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.mcp_tool.mcp_session_manager import MCPSessionManager, StreamableHTTPConnectionParams
from google.genai import types

from scoped_agent.agent.agent import TOKEN_KEY, header_provider
from scoped_agent.auth import AUD_GATEWAY, AUD_SHOP, AuthError, mint_demo_token, verify_token
from scoped_agent.session_guard import SessionAccessDenied, create_user_session, require_own_session

SCOPES = ["shop:usage.read", "learn:usage.read"]


def tok(user, aud=AUD_GATEWAY, scopes=SCOPES, ttl=300):
    return mint_demo_token(user, aud, scopes, ttl)


async def call(mcp_url, token, name):
    mgr = MCPSessionManager(StreamableHTTPConnectionParams(url=mcp_url))
    s = await mgr.create_session(headers={"Authorization": f"Bearer {token}"})
    res = await s.call_tool(name, {})
    await mgr.close()
    return json.loads(res.content[0].text)


# ---- axis 2: data scope -------------------------------------------------------------
async def test_each_user_sees_only_own_data(mcp_url):
    a = await call(mcp_url, tok("user-a"), "get_my_shop_usage")
    b = await call(mcp_url, tok("user-b"), "get_my_shop_usage")
    assert a["features_used"] == ["wishlist", "coupon"]
    assert b["features_used"] == ["search"]


async def test_interleaved_requests_do_not_mix(mcp_url):
    # Alternate users on the same MCP server; connection reuse must not leak identity.
    for _ in range(3):
        assert (await call(mcp_url, tok("user-a"), "get_my_learn_usage"))["registered"] is False
        assert (await call(mcp_url, tok("user-b"), "get_my_learn_usage"))["registered"] is True


async def test_tools_take_no_user_id_argument(mcp_url):
    mgr = MCPSessionManager(StreamableHTTPConnectionParams(url=mcp_url))
    s = await mgr.create_session(headers={"Authorization": f"Bearer {tok('user-a')}"})
    for t in (await s.list_tools()).tools:
        assert not t.input_schema.get("properties"), f"{t.name} must not accept parameters"
    await mgr.close()


async def test_missing_or_invalid_token_is_rejected(mcp_url):
    r = await call(mcp_url, "garbage", "get_my_shop_usage")
    assert "error" in r


async def test_scope_is_enforced_downstream(mcp_url):
    # The user did not consent to shop scope -> the MCP server cannot mint a shop token.
    r = await call(mcp_url, tok("user-a", scopes=["learn:usage.read"]), "get_my_shop_usage")
    assert "error" in r and "features_used" not in r


def test_audience_is_enforced():
    with pytest.raises(AuthError):
        verify_token(tok("user-a", aud=AUD_SHOP), AUD_GATEWAY)


def test_expired_token_rejected():
    with pytest.raises(AuthError):
        verify_token(tok("user-a", ttl=-5), AUD_GATEWAY)


# ---- sessions -----------------------------------------------------------------------
async def test_cannot_open_another_users_session():
    svc = InMemorySessionService()
    sid_a = await create_user_session(svc, "app", tok("user-a"))
    assert (await require_own_session(svc, "app", tok("user-a"), sid_a)).user_id == "user-a"
    with pytest.raises(SessionAccessDenied):
        await require_own_session(svc, "app", tok("user-b"), sid_a)


async def test_client_chosen_session_id_is_not_auto_created():
    svc = InMemorySessionService()
    with pytest.raises(SessionAccessDenied):
        await require_own_session(svc, "app", tok("user-a"), "attacker-chosen-id")


# ---- token handling in ADK ----------------------------------------------------------
class ProbeAgent(BaseAgent):
    """Reads what a header_provider would see during an invocation."""

    seen: dict = {}

    async def _run_async_impl(self, ctx):
        ProbeAgent.seen = header_provider(ReadonlyContext(ctx))
        yield Event(
            author=self.name,
            content=types.Content(role="model", parts=[types.Part(text="ok")]),
        )


async def test_temp_token_reaches_header_provider_but_is_not_persisted():
    svc = InMemorySessionService()
    runner = Runner(app_name="app", agent=ProbeAgent(name="probe"), session_service=svc)
    t = tok("user-a")
    sid = await create_user_session(svc, "app", t)
    async for _ in runner.run_async(
        user_id="user-a",
        session_id=sid,
        new_message=types.Content(role="user", parts=[types.Part(text="hi")]),
        state_delta={TOKEN_KEY: t},
    ):
        pass
    assert ProbeAgent.seen == {"Authorization": f"Bearer {t}"}
    stored = await svc.get_session(app_name="app", user_id="user-a", session_id=sid)
    assert t not in json.dumps(stored.state, default=str)
    assert all(t not in json.dumps(e.model_dump(mode="json"), default=str) for e in stored.events)
