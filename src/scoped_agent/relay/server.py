"""Relay between the app and the agent. Verifies the user's ID token, takes user_id from it,
and passes the token to Agent Runtime as `temp:` state for this invocation only."""
from __future__ import annotations

import json
import os

import httpx
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..auth import AuthError, bearer_from_header
from ..idp import verify_id_token

TOKEN_KEY = "temp:access_token"


def _access_token() -> str:
    import google.auth
    import google.auth.transport.requests

    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(google.auth.transport.requests.Request())
    return creds.token


def build_app(engine_url: str, access_token=_access_token, transport=None) -> Starlette:
    async def ask(request: Request) -> JSONResponse:
        try:
            token = bearer_from_header(request.headers.get("authorization"))
            user = await run_in_threadpool(verify_id_token, token)
        except AuthError:
            return JSONResponse({"error": "invalid_token"}, status_code=401)
        body = await request.json()
        headers = {"Authorization": f"Bearer {await run_in_threadpool(access_token)}"}
        async with httpx.AsyncClient(headers=headers, timeout=120, transport=transport) as c:
            async def query(method: str, **kw):
                return await c.post(f"{engine_url}:query", json={"class_method": method, "input": kw})

            sid = body.get("session_id")
            if sid:  # never auto-create a session with a client-chosen id
                r = await query("async_get_session", user_id=user.user_id, session_id=sid)
                if r.status_code != 200 or not r.json().get("output"):
                    return JSONResponse({"error": "session_not_found"}, status_code=404)
            else:
                r = await query("async_create_session", user_id=user.user_id)
                if r.status_code != 200:
                    return JSONResponse({"error": "agent_error", "status": r.status_code}, status_code=502)
                sid = r.json()["output"]["id"]

            out = {"session_id": sid, "tools": [], "text": ""}
            payload = {
                "class_method": "async_stream_query",
                "input": {
                    "user_id": user.user_id,
                    "session_id": sid,
                    "message": body["text"],
                    "state_delta": {TOKEN_KEY: token},
                },
            }
            async with c.stream("POST", f"{engine_url}:streamQuery?alt=sse", json=payload) as r:
                if r.status_code != 200:
                    return JSONResponse({"error": "agent_error", "status": r.status_code}, status_code=502)
                async for line in r.aiter_lines():
                    line = line.removeprefix("data:").strip()
                    if not line:
                        continue
                    ev = json.loads(line)
                    if "content" not in ev and ("code" in ev or "error" in ev):
                        return JSONResponse({"error": "agent_error"}, status_code=502)
                    for p in (ev.get("content") or {}).get("parts") or []:
                        if fr := p.get("function_response"):
                            out["tools"].append({"name": fr["name"], "response": fr["response"]})
                        elif p.get("text") and not p.get("thought"):
                            out["text"] += p["text"]
        return JSONResponse(out)

    return Starlette(routes=[Route("/ask", ask, methods=["POST"])])
