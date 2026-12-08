"""Stage 1: users sharing one Runner and one McpToolset in parallel must not get each other's data.
The model is a fake one that always calls both tools, so nothing is sent to a model provider."""
import asyncio
import json

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.adk.sessions import InMemorySessionService
from google.genai import types

from scoped_agent.agent.agent import TOKEN_KEY
from scoped_agent.agent.app import APP_NAME, build_runner, create_user_session
from scoped_agent.auth import AUD_GATEWAY, mint_demo_token
from scoped_agent.services.mock_services import LEARN_DB, SHOP_DB

SCOPES = ["shop:usage.read", "learn:usage.read"]
USERS = ["user-a", "user-b", "user-c"]
RUNS_PER_USER = 20
TOOLS = {"get_my_shop_usage": SHOP_DB, "get_my_learn_usage": LEARN_DB}


class BothToolsModel(BaseLlm):
    model: str = "both-tools"

    async def generate_content_async(self, llm_request, stream=False):
        last = llm_request.contents[-1].parts or []
        if any(p.function_response for p in last):
            parts = [types.Part(text="done")]
        else:
            parts = [types.Part(function_call=types.FunctionCall(name=n, args={})) for n in TOOLS]
        yield LlmResponse(content=types.Content(role="model", parts=parts))


async def _run(runner, user):
    token = mint_demo_token(user, AUD_GATEWAY, SCOPES)
    sid = await create_user_session(runner.session_service, APP_NAME, token)
    got = {}
    async for ev in runner.run_async(
        user_id=user,
        session_id=sid,
        new_message=types.Content(role="user", parts=[types.Part(text="hi")]),
        state_delta={TOKEN_KEY: token},
    ):
        for p in (ev.content.parts if ev.content else []) or []:
            if p.function_response:
                r = p.function_response
                got[r.name] = json.loads(r.response["content"][0]["text"])
    return user, got


async def test_parallel_users_on_one_runner_do_not_mix(mcp_url, monkeypatch):
    monkeypatch.setenv("MCP_URL", mcp_url)
    runner = build_runner(InMemorySessionService(), model=BothToolsModel(model="both-tools"))
    results = await asyncio.gather(*(_run(runner, u) for _ in range(RUNS_PER_USER) for u in USERS))
    assert len(results) == len(USERS) * RUNS_PER_USER
    for user, got in results:
        expected = {
            n: {"registered": db[user]["registered"], "features_used": db[user]["features_used"]}
            for n, db in TOOLS.items()
        }
        assert got == expected, f"{user} got {got}"
