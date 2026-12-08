"""Entry points a web layer would call. user_id always comes from the verified token."""
from __future__ import annotations

from google.adk.runners import Runner
from google.genai import types

from ..session_guard import create_user_session, require_own_session, user_id_from_token
from .agent import TOKEN_KEY, build_agent

APP_NAME = "recommend_app"


def build_runner(session_service, model=None) -> Runner:
    return Runner(app_name=APP_NAME, agent=build_agent(model), session_service=session_service)


async def ask(runner: Runner, token: str, session_id: str, text: str) -> str:
    await require_own_session(runner.session_service, APP_NAME, token, session_id)
    user_id = user_id_from_token(token)
    out = ""
    async for ev in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text=text)]),
        state_delta={TOKEN_KEY: token},
    ):
        if ev.is_final_response() and ev.content and ev.content.parts:
            out += "".join(p.text or "" for p in ev.content.parts)
    return out


__all__ = ["ask", "build_runner", "create_user_session", "APP_NAME"]
