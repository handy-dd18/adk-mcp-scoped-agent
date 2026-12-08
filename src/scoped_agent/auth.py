"""Token helpers (DEMO: HS256). In production, verify IdP-issued RS256/ES256 JWTs via JWKS
and use the IdP's token-exchange endpoint (RFC 8693) instead of `exchange_token`."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass

import jwt

ALG = "HS256"
AUD_GATEWAY = "mcp-gateway"  # audience of the end-user token the agent forwards
AUD_SHOP = "shop-service"
AUD_LEARN = "learn-service"


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    user_id: str
    scopes: frozenset[str]


def _secret() -> str:
    return os.environ.get("DEMO_JWT_SECRET", "change-me-demo-only-secret-32bytes-min")


def mint_demo_token(user_id: str, audience: str, scopes: list[str], ttl: int = 300) -> str:
    now = int(time.time())
    return jwt.encode(
        {"sub": user_id, "aud": audience, "scope": " ".join(scopes), "iat": now, "exp": now + ttl},
        _secret(),
        algorithm=ALG,
    )


def verify_token(token: str, audience: str) -> Principal:
    try:
        claims = jwt.decode(token, _secret(), algorithms=[ALG], audience=audience)
    except jwt.PyJWTError as e:
        raise AuthError(str(e)) from e
    sub = claims.get("sub")
    if not sub:
        raise AuthError("missing sub")
    return Principal(user_id=sub, scopes=frozenset(claims.get("scope", "").split()))


def bearer_from_header(value: str | None) -> str:
    if not value or not value.lower().startswith("bearer "):
        raise AuthError("missing bearer token")
    return value[7:].strip()


def exchange_token(user_token: str, audience: str, scopes: list[str]) -> str:
    """Narrow the user's token to one downstream audience/scope with a short TTL.
    The subject is carried over; the MCP server can never choose a different user."""
    p = verify_token(user_token, AUD_GATEWAY)
    missing = set(scopes) - p.scopes
    if missing:  # the user never consented to this scope -> never mint it
        raise AuthError(f"scope not granted by user: {sorted(missing)}")
    return mint_demo_token(p.user_id, audience, scopes, ttl=60)
