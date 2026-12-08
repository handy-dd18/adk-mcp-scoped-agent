"""Mock ShopService / LearnService APIs. Each enforces the caller's own data only."""
from __future__ import annotations

import os

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..auth import AUD_LEARN, AUD_SHOP, AuthError, bearer_from_header, verify_token
from ..idp import verify_id_token, verify_issued_token

SHOP_DB = {
    "user-a": {"registered": True, "plan": "premium", "features_used": ["wishlist", "coupon"]},
    "user-b": {"registered": True, "plan": "free", "features_used": ["search"]},
    "user-c": {"registered": False, "plan": None, "features_used": []},
}
LEARN_DB = {
    "user-a": {"registered": False, "plan": None, "features_used": []},
    "user-b": {"registered": True, "plan": "standard", "features_used": ["quiz", "video"]},
    "user-c": {"registered": True, "plan": "free", "features_used": ["video"]},
}


def _verify(token: str, audience: str, scope: str):
    """SERVICE_TOKEN_MODE: demo (HS256), idp (accept the ID token), issuer (accept the issuer's token only)."""
    mode = os.environ.get("SERVICE_TOKEN_MODE", "demo")
    if mode == "idp":
        return verify_id_token(token), True  # an ID token has no scope to check
    p = verify_issued_token(token, audience) if mode == "issuer" else verify_token(token, audience)
    return p, scope in p.scopes


def _handler(db: dict, audience: str, scope: str):
    async def handle(request: Request) -> JSONResponse:
        try:
            token = bearer_from_header(request.headers.get("authorization"))
            principal, allowed = await run_in_threadpool(_verify, token, audience, scope)
        except AuthError as e:
            return JSONResponse({"error": str(e)}, status_code=401)
        if not allowed:
            return JSONResponse({"error": "insufficient_scope"}, status_code=403)
        # The subject comes from the token only. There is no user-id parameter.
        return JSONResponse(db.get(principal.user_id.removeprefix(os.environ.get("USER_PREFIX", "")), {"registered": False, "features_used": []}))

    return handle


def build_app() -> Starlette:
    return Starlette(
        routes=[
            Route("/shop/me/usage", _handler(SHOP_DB, AUD_SHOP, "shop:usage.read")),
            Route("/learn/me/usage", _handler(LEARN_DB, AUD_LEARN, "learn:usage.read")),
        ]
    )
