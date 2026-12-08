"""Tokens used on Google Cloud: Identity Platform ID tokens (RS256) and the issuer's ES256 tokens."""
from __future__ import annotations

import os
from functools import lru_cache

import jwt

from .auth import AuthError, Principal

JWKS = "https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com"
ISSUER = "scoped-agent-issuer"


@lru_cache(maxsize=1)
def _jwks() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(JWKS)


def _id_token_key(token: str):
    return _jwks().get_signing_key_from_jwt(token).key


def _principal(claims: dict, scopes) -> Principal:
    if not claims.get("sub"):
        raise AuthError("missing sub")
    return Principal(user_id=claims["sub"], scopes=frozenset(scopes))


def verify_id_token(token: str) -> Principal:
    """The audience of an ID token is always the project id, and it has no scope."""
    project = os.environ["PROJECT_ID"]
    try:
        claims = jwt.decode(
            token,
            _id_token_key(token),
            algorithms=["RS256"],
            audience=project,
            issuer=f"https://securetoken.google.com/{project}",
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as e:
        raise AuthError(type(e).__name__) from e
    return _principal(claims, [])


def verify_issued_token(token: str, audience: str) -> Principal:
    try:
        claims = jwt.decode(
            token,
            os.environ["ISSUER_PUBLIC_KEY"],
            algorithms=["ES256"],
            audience=audience,
            issuer=ISSUER,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.PyJWTError as e:
        raise AuthError(type(e).__name__) from e
    return _principal(claims, claims.get("scope", "").split())
