"""Caller identity for Cloud Run IAM. It goes in X-Serverless-Authorization so that
Authorization stays free for the end user's token."""
from __future__ import annotations

import asyncio
import time

import google.auth.transport.requests
import jwt
from google.oauth2 import id_token

_cache: dict[str, tuple[str, float]] = {}


def caller_headers(audience: str) -> dict[str, str]:
    if not audience.startswith("https://"):  # local run
        return {}
    token, exp = _cache.get(audience, ("", 0.0))
    if exp - time.time() < 300:
        token = id_token.fetch_id_token(google.auth.transport.requests.Request(), audience)
        exp = jwt.decode(token, options={"verify_signature": False})["exp"]
        _cache[audience] = (token, exp)
    return {"X-Serverless-Authorization": f"Bearer {token}"}


async def acaller_headers(audience: str) -> dict[str, str]:
    return await asyncio.to_thread(caller_headers, audience)
