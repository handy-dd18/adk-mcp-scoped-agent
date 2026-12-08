"""Mock ShopService / LearnService APIs. Each enforces the caller's own data only."""
from __future__ import annotations

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..auth import AUD_LEARN, AUD_SHOP, AuthError, bearer_from_header, verify_token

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


def _handler(db: dict, audience: str, scope: str):
    async def handle(request: Request) -> JSONResponse:
        try:
            token = bearer_from_header(request.headers.get("authorization"))
            principal = verify_token(token, audience)
        except AuthError as e:
            return JSONResponse({"error": str(e)}, status_code=401)
        if scope not in principal.scopes:
            return JSONResponse({"error": "insufficient_scope"}, status_code=403)
        # The subject comes from the token only. There is no user-id parameter.
        return JSONResponse(db.get(principal.user_id, {"registered": False, "features_used": []}))

    return handle


def build_app() -> Starlette:
    return Starlette(
        routes=[
            Route("/shop/me/usage", _handler(SHOP_DB, AUD_SHOP, "shop:usage.read")),
            Route("/learn/me/usage", _handler(LEARN_DB, AUD_LEARN, "learn:usage.read")),
        ]
    )
