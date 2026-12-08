"""What can the agent's service account reach without a user token? Impersonates it from a laptop.

  SHOP_URL, LEARN_URL, ISSUER_URL, MCP_URL are required. Needs serviceAccountTokenCreator on the agent account.
  Session contents are never printed, only status codes and counts.
"""
import json
import os
import subprocess

import httpx
from idp_users import PREFIX, PROJECT, ROOT

SA = f"{PREFIX}-agent@{PROJECT}.iam.gserviceaccount.com"
REGION = os.environ["REGION"]
ENGINE = (ROOT / ".lab" / "engine").read_text().strip()
BASE = f"https://{REGION}-aiplatform.googleapis.com/v1beta1/{ENGINE}"


def gcloud(*args):
    return subprocess.check_output(
        ["gcloud", "auth", *args, f"--impersonate-service-account={SA}"], text=True, stderr=subprocess.DEVNULL
    ).strip()


def run(name, url, method="GET", **kw):
    idt = gcloud("print-identity-token", f"--audiences={url.split('/', 3)[0]}//{url.split('/', 3)[2]}", "--include-email")
    r = httpx.request(method, url, headers={"X-Serverless-Authorization": f"Bearer {idt}", **kw.pop("headers", {})}, timeout=60, **kw)
    layer = "app" if any(t in r.headers.get("content-type", "") for t in ("json", "event-stream")) else "Cloud Run IAM"
    print(f"{name}: {r.status_code} ({layer})")


print("== 5-1 services, with the agent's own identity only")
run("shop", os.environ["SHOP_URL"] + "/shop/me/usage")
run("learn", os.environ["LEARN_URL"] + "/learn/me/usage")
run("issuer", os.environ["ISSUER_URL"] + "/token", "POST", json={"audience": "shop-service", "scope": "shop:usage.read"})
mcp_headers = {"Accept": "application/json, text/event-stream"}
call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "get_my_shop_usage", "arguments": {}}}
run("mcp (tools/call, no user token)", os.environ["MCP_URL"], "POST", json=call, headers=mcp_headers)

print("== 5-2 sessions, with the agent's own identity only")
h = {"Authorization": f"Bearer {gcloud('print-access-token')}"}
with httpx.Client(headers=h, timeout=60) as c:
    r = c.get(f"{BASE}/sessions", params={"pageSize": 100})
    sessions = r.json().get("sessions", [])
    owners = sorted({s.get("userId", "") for s in sessions if s.get("userId", "").startswith(f"{PREFIX}-")})
    print("list all sessions:", r.status_code, "count:", len(sessions), "test users seen:", owners)
    for u in owners:
        s = next(x for x in sessions if x.get("userId") == u)
        ev = c.get(f"https://{REGION}-aiplatform.googleapis.com/v1beta1/{s['name']}/events")
        body = json.dumps(ev.json())
        print(
            f"read events of {u}:", ev.status_code,
            "events:", len(ev.json().get("sessionEvents", [])),
            "has tool results:", "features_used" in body,
            "has a JWT:", "eyJ" in body,
        )
