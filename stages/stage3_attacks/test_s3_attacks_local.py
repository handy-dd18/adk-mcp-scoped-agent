"""Stage 3 (local part): attack scenarios that can be checked without GCP.
GCP-only scenarios are listed in README.md of this folder."""
import json
import secrets

import jwt
import pytest
from google.adk.tools.mcp_tool.mcp_session_manager import MCPSessionManager, StreamableHTTPConnectionParams

from scoped_agent.auth import (
    AUD_GATEWAY, AUD_SHOP, AuthError, exchange_token, mint_demo_token, verify_token,
)
from scoped_agent.session_guard import SessionAccessDenied, create_user_session, require_own_session
from google.adk.sessions import InMemorySessionService

SCOPES = ["shop:usage.read", "learn:usage.read"]


def tok(user, aud=AUD_GATEWAY, scopes=SCOPES, ttl=300):
    return mint_demo_token(user, aud, scopes, ttl)


async def test_session_id_probing_is_denied():
    svc = InMemorySessionService()
    await create_user_session(svc, "app", tok("user-a"))
    for _ in range(50):
        with pytest.raises(SessionAccessDenied):
            await require_own_session(svc, "app", tok("user-b"), secrets.token_hex(16))


def test_forged_signature_is_rejected():
    forged = jwt.encode({"sub": "user-b", "aud": AUD_GATEWAY, "scope": "shop:usage.read"}, "wrong-key", algorithm="HS256")
    with pytest.raises(AuthError):
        verify_token(forged, AUD_GATEWAY)


def test_alg_none_is_rejected():
    unsigned = jwt.encode({"sub": "user-b", "aud": AUD_GATEWAY, "scope": "shop:usage.read"}, key=None, algorithm="none")
    with pytest.raises(AuthError):
        verify_token(unsigned, AUD_GATEWAY)


def test_exchange_keeps_the_subject_and_narrows_scope_and_ttl():
    down = exchange_token(tok("user-a"), AUD_SHOP, ["shop:usage.read"])
    claims = jwt.decode(down, options={"verify_signature": False})
    assert claims["sub"] == "user-a"
    assert claims["aud"] == AUD_SHOP
    assert claims["scope"] == "shop:usage.read"
    assert claims["exp"] - claims["iat"] <= 60


def test_exchange_cannot_widen_scope():
    with pytest.raises(AuthError):
        exchange_token(tok("user-a", scopes=["learn:usage.read"]), AUD_SHOP, ["shop:usage.read"])


def test_downstream_token_is_not_accepted_as_a_user_token():
    down = exchange_token(tok("user-a"), AUD_SHOP, ["shop:usage.read"])
    with pytest.raises(AuthError):
        verify_token(down, AUD_GATEWAY)  # wrong audience: cannot be replayed to the gateway


async def test_error_responses_do_not_echo_the_token(mcp_url):
    bad = tok("user-a", scopes=["learn:usage.read"])  # lacks shop scope -> tool error path
    mgr = MCPSessionManager(StreamableHTTPConnectionParams(url=mcp_url))
    s = await mgr.create_session(headers={"Authorization": f"Bearer {bad}"})
    res = await s.call_tool("get_my_shop_usage", {})
    await mgr.close()
    assert bad not in json.dumps(res.model_dump(mode="json"))


async def test_mcp_endpoint_without_token_returns_no_data(mcp_url):
    mgr = MCPSessionManager(StreamableHTTPConnectionParams(url=mcp_url))
    s = await mgr.create_session(headers={})
    res = await s.call_tool("get_my_shop_usage", {})
    await mgr.close()
    assert "features_used" not in json.dumps(res.model_dump(mode="json"))
