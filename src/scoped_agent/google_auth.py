"""Caller identity for Cloud Run IAM. It goes in X-Serverless-Authorization so that
Authorization stays free for the end user's token."""
from __future__ import annotations

import asyncio
import os
import time

import google.auth
import google.auth.transport.requests
import jwt
from google.auth import impersonated_credentials
from google.oauth2 import id_token

_cache: dict[str, tuple[str, float]] = {}


def _fetch(audience: str) -> str:
    """With INVOKER_SA, ask IAM for an ID token of that account. An Agent Identity token is bound to the
    agent's certificate, so the call must use mTLS; google-auth does that, a plain HTTP client gets 401."""
    sa = os.environ.get("INVOKER_SA")
    request = google.auth.transport.requests.Request()
    if not sa:
        return id_token.fetch_id_token(request, audience)
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]
    source, _ = google.auth.default(scopes=scopes)
    target = impersonated_credentials.Credentials(source_credentials=source, target_principal=sa, target_scopes=scopes)
    creds = impersonated_credentials.IDTokenCredentials(target, target_audience=audience, include_email=True)
    creds.refresh(request)
    return creds.token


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
