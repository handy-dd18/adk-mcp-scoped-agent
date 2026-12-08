"""Does a failed call leave the per-request token in the Agent Runtime log? Uses markers, not real tokens."""
import json
import os
import secrets
import subprocess
import time

import httpx
from idp_users import PREFIX, PROJECT, ROOT

ENGINE = (ROOT / ".lab" / "engine").read_text().strip()
URL = f"https://{os.environ['REGION']}-aiplatform.googleapis.com/v1/{ENGINE}"
token = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
c = httpx.Client(headers={"Authorization": f"Bearer {token}", "x-goog-user-project": PROJECT}, timeout=120)
user = f"{PREFIX}-user-a"


def stream(method, **kw):
    r = c.post(f"{URL}:streamQuery?alt=sse", json={"class_method": method, "input": kw})
    return r.status_code, r.text


def fake():
    return "FAKETOKEN" + secrets.token_hex(12)


m = {k: fake() for k in ("unknown session", "missing message", "wrong message type", "authorizations, empty user_id")}
res = {
    "unknown session": stream("async_stream_query", user_id=user, session_id="1234567890", message="hi",
                              state_delta={"temp:access_token": m["unknown session"]}),
    "missing message": stream("async_stream_query", user_id=user, state_delta={"temp:access_token": m["missing message"]}),
    "wrong message type": stream("async_stream_query", user_id=user, message=123,
                                 state_delta={"temp:access_token": m["wrong message type"]}),
    "authorizations, empty user_id": stream("streaming_agent_run_with_events", request_json=json.dumps({
        "user_id": "", "message": {"role": "user", "parts": [{"text": "hi"}]},
        "authorizations": {"access_token": {"access_token": m["authorizations, empty user_id"]}}})),
}
time.sleep(60)
for k, (status, text) in res.items():
    r = c.post("https://logging.googleapis.com/v2/entries:list", json={
        "resourceNames": [f"projects/{PROJECT}"], "pageSize": 100,
        "filter": f'resource.labels.reasoning_engine_id="{ENGINE.split("/")[-1]}" AND timestamp>="{time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 600))}" AND "{m[k]}"'})
    r.raise_for_status()
    e = r.json().get("entries", [])
    print(f"{k}: HTTP {status}, token in the response: {m[k] in text}, log entries with the token: {len(e)}")
    if e:
        print("    e.g.", (e[0].get("textPayload") or json.dumps(e[0].get("jsonPayload")))[:330].replace("\n", " "))
