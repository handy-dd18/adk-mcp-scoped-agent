"""Caller identity for Cloud Run IAM. It goes in X-Serverless-Authorization so that
Authorization stays free for the end user's token."""
from __future__ import annotations

import asyncio
import os
import time

import google.auth
import google.auth.transport.requests
import httpx
import jwt
from google.oauth2 import id_token

_cache: dict[str, tuple[str, float]] = {}


def _fetch(audience: str) -> str:
    """With INVOKER_SA, ask IAM for an ID token of that account (Agent Identity has no metadata ID token)."""
    sa = os.environ.get("INVOKER_SA")
    request = google.auth.transport.requests.Request()
    if not sa:
        return id_token.fetch_id_token(request, audience)
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(request)
    r = httpx.post(
        f"https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/{sa}:generateIdToken",
        headers={"Authorization": f"Bearer {creds.token}"},
        json={"audience": audience, "includeEmail": True},
        timeout=20,
    )
    r.raise_for_status()
    return r.json()["token"]


def caller_headers(audience: str) -> dict[str, str]:
    if not audience.startswith("https://"):  # local run
        return {}
    token, exp = _cache.get(audience, ("", 0.0))
    if exp - time.time() < 300:
        token = _fetch(audience)
        exp = jwt.decode(token, options={"verify_signature": False})["exp"]
        _cache[audience] = (token, exp)
    return {"X-Serverless-Authorization": f"Bearer {token}"}


async def acaller_headers(audience: str) -> dict[str, str]:
    return await asyncio.to_thread(caller_headers, audience)
