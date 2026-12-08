"""Derive user_id from the verified token and bind sessions to it.
Never accept user_id from the client, and never auto-create a session with a client-chosen id."""
from __future__ import annotations

import uuid

from .auth import AUD_GATEWAY, verify_token


class SessionAccessDenied(Exception):
    pass


def user_id_from_token(token: str) -> str:
    return verify_token(token, AUD_GATEWAY).user_id


async def create_user_session(session_service, app_name: str, token: str) -> str:
    """Create a session with a server-generated id."""
    user_id = user_id_from_token(token)
    s = await session_service.create_session(
        app_name=app_name, user_id=user_id, session_id=uuid.uuid4().hex
    )
    return s.id


async def require_own_session(session_service, app_name: str, token: str, session_id: str):
    user_id = user_id_from_token(token)
    s = await session_service.get_session(app_name=app_name, user_id=user_id, session_id=session_id)
    if s is None or s.user_id != user_id:
        raise SessionAccessDenied("session not found for this user")
    return s
