"""Token issuer. Swaps a user's ID token for a 60-second token with one audience and one scope.
The private key stays in Cloud KMS. Cloud Run IAM decides who may call this service."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time

import httpx
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..auth import AUD_LEARN, AUD_SHOP, AuthError, bearer_from_header
from ..idp import ISSUER, verify_id_token

TTL = 60
AUDIENCE_SCOPES = {AUD_SHOP: {"shop:usage.read"}, AUD_LEARN: {"learn:usage.read"}}
# Mock consent records: user-c never agreed to ShopService.
GRANTS = {
    "user-a": {"shop:usage.read", "learn:usage.read"},
    "user-b": {"shop:usage.read", "learn:usage.read"},
    "user-c": {"learn:usage.read"},
}


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def kms_sign(digest: bytes) -> bytes:
    import google.auth
    import google.auth.transport.requests

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloudkms"])
    creds.refresh(google.auth.transport.requests.Request())
    r = httpx.post(
        f"https://cloudkms.googleapis.com/v1/{os.environ['KMS_KEY_VERSION']}:asymmetricSign",
        headers={"Authorization": f"Bearer {creds.token}"},
        json={"digest": {"sha256": base64.b64encode(digest).decode()}},
        timeout=10,
    )
    r.raise_for_status()
    return base64.b64decode(r.json()["signature"])


def issue(user_id: str, audience: str, scope: str, sign=kms_sign) -> str:
    now = int(time.time())
    claims = {"iss": ISSUER, "sub": user_id, "aud": audience, "scope": scope, "iat": now, "exp": now + TTL}
    body = ".".join(_b64(json.dumps(x, separators=(",", ":")).encode()) for x in ({"alg": "ES256", "typ": "JWT"}, claims))
    r, s = decode_dss_signature(sign(hashlib.sha256(body.encode()).digest()))
    return f"{body}.{_b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


def build_app(sign=kms_sign) -> Starlette:
    async def token(request: Request) -> JSONResponse:
        try:
            user = await run_in_threadpool(verify_id_token, bearer_from_header(request.headers.get("authorization")))
        except AuthError:
            return JSONResponse({"error": "invalid_token"}, status_code=401)
        body = await request.json()
        audience, scope = body.get("audience"), body.get("scope")
        if scope not in AUDIENCE_SCOPES.get(audience, set()):
            return JSONResponse({"error": "invalid_target"}, status_code=400)
        if scope not in GRANTS.get(user.user_id.removeprefix(os.environ.get("USER_PREFIX", "")), set()):
            return JSONResponse({"error": "scope_not_granted"}, status_code=403)
        issued = await run_in_threadpool(issue, user.user_id, audience, scope, sign)
        return JSONResponse({"access_token": issued, "expires_in": TTL})

    return Starlette(routes=[Route("/token", token, methods=["POST"])])
