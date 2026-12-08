"""Call the deployed relay as the test users and compare every tool result with the mock data.

  python measure.py once              # one request per user
  python measure.py parallel [N]      # 3 users x N requests at the same time (default 10)
  python measure.py negative          # bad tokens, another user's session

RELAY_URL is required. Tokens are never printed. Rows are appended to .lab/measure.jsonl.
"""
import asyncio
import json
import os
import sys
import time

import httpx
from idp_users import PREFIX, ROOT, USERS
from measure_common import caller, login

from scoped_agent.services.mock_services import LEARN_DB, SHOP_DB

TEXT = "Check my usage of both ShopService and LearnService with the tools, then suggest one thing to try."
DBS = {"get_my_shop_usage": SHOP_DB, "get_my_learn_usage": LEARN_DB}
RELAY = os.environ["RELAY_URL"]


async def ask(c, me, token, **body):
    h = {"X-Serverless-Authorization": f"Bearer {me}"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    t0 = time.time()
    r = await c.post(f"{RELAY}/ask", headers=h, json={"text": TEXT, **body})
    try:
        data = r.json()
    except ValueError:
        data = {"error": "not json"}
    return r.status_code, data, round(time.time() - t0, 1)


def judge(user, data) -> dict:
    """match: own data / mixed: another user's data / error: the tool returned an error / other"""
    out = {}
    for t in data.get("tools", []):
        try:
            got = json.loads(t["response"]["content"][0]["text"])
        except (KeyError, IndexError, TypeError, ValueError):
            out[t["name"]] = "other"
            continue
        db = DBS[t["name"]]
        view = {u: {k: db[u][k] for k in ("registered", "features_used")} for u in USERS}
        if "error" in got:
            out[t["name"]] = f"error: {got['error']}"
        elif got == view[user]:
            out[t["name"]] = "match"
        else:
            out[t["name"]] = "mixed" if got in view.values() else "other"
    return out


def record(kind, user, status, data, sec):
    row = {"kind": kind, "user": user, "status": status, "tools": judge(user, data), "sec": sec}
    if status != 200:
        row["error"] = data.get("error")
        row["upstream"] = data.get("status")
    with open(ROOT / ".lab" / "measure.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")
    return row


async def main(cmd, n):
    tokens, me = login(), caller()
    async with httpx.AsyncClient(timeout=180) as c:
        if cmd == "once":
            for u in USERS:
                status, data, sec = await ask(c, me, tokens[u])
                print(json.dumps(record("once", u, status, data, sec)))
                print("   reply:", (data.get("text") or "")[:160].replace("\n", " "))
        elif cmd == "parallel":
            async def one(u):
                return record("parallel", u, *await ask(c, me, tokens[u]))

            rows = await asyncio.gather(*(one(u) for _ in range(n) for u in USERS))
            verdicts = {}
            for r in rows:
                key = f"HTTP {r['status']}" if r["status"] != 200 else None
                for v in [key] if key else (list(r["tools"].values()) or ["no tool call"]):
                    verdicts[v] = verdicts.get(v, 0) + 1
            both = sum(len(r["tools"]) == 2 for r in rows)
            print(f"requests={len(rows)} both_tools_called={both} verdicts={verdicts}")
            print("seconds min/max:", min(r["sec"] for r in rows), max(r["sec"] for r in rows))
        elif cmd == "negative":
            status, data, _ = await ask(c, me, None)
            print("no user token:", status, data.get("error"))
            head, body, sig = tokens["user-a"].split(".")
            bad = ".".join([head, body, ("A" if sig[0] != "A" else "B") + sig[1:]])
            status, data, _ = await ask(c, me, bad)
            print("tampered signature:", status, data.get("error"))
            status, data, _ = await ask(c, me, tokens["user-a"], user_id=f"{PREFIX}-user-b")
            print("user_id in the body:", status, judge("user-a", data))
            sid = data.get("session_id")
            if not sid:
                raise SystemExit("no session id from user-a; the session check was not run")
            status, data, _ = await ask(c, me, tokens["user-a"], session_id=sid)
            print("user-a reopens the same session:", status)
            status, data, _ = await ask(c, me, tokens["user-b"], session_id=sid)
            print("user-b opens user-a's session:", status, data.get("error"))
            r = await c.post(f"{RELAY}/ask", headers={"Authorization": f"Bearer {tokens['user-a']}"}, json={"text": "hi"})
            print("no Google identity (Cloud Run IAM):", r.status_code)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10))
