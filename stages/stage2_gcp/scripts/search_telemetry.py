"""Download the logs and traces of this lab to .lab/ and search them for tokens and user data.
Prints counts and places only.   python search_telemetry.py [hours]"""
import base64
import collections
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import httpx
from idp_users import PREFIX, PROJECT, ROOT

HOURS = float(sys.argv[1]) if len(sys.argv) > 1 else 3
START = (datetime.now(timezone.utc) - timedelta(hours=HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
END = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
engines = [p.read_text().strip().split("/")[-1] for p in (ROOT / ".lab").glob("engine*")]
gw = ROOT / ".lab" / "engine-gw"
gw_engine = gw.read_text().strip().split("/")[-1] if gw.exists() else ""
token = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
c = httpx.Client(headers={"Authorization": f"Bearer {token}", "x-goog-user-project": PROJECT}, timeout=60)

JWT = re.compile(r"eyJ[\w-]{10,}\.(eyJ[\w-]{10,})(\.[\w-]*)?")
DATA = {
    "tool result (features_used)": "features_used",
    "user-a data (wishlist)": "wishlist",
    "user-b data (quiz)": "quiz",
    "user id": f"{PREFIX}-user-",
    "email": "@example.com",
    "question text": "Check my usage of both",
}


def jwt_kind(m) -> str:
    p = m.group(1)
    try:
        iss = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4))).get("iss", "?")
    except ValueError:
        iss = "unreadable"
    sig = (m.group(2) or "")[1:]
    state = "with signature" if len(sig) > 40 and "REMOVED" not in sig else "signature removed"
    return f"JWT iss={iss.replace(PROJECT, 'PROJECT_ID')} ({state})"


def scan(items, place):
    hits, n = collections.Counter(), collections.Counter()
    for it in items:
        where = place(it)
        n[where] += 1
        text = json.dumps(it, ensure_ascii=False)
        for k in {jwt_kind(m) for m in JWT.finditer(text)} | {k for k, v in DATA.items() if v in text}:
            hits[(where, k)] += 1
    for w in sorted(n):
        print(f"{w}: {n[w]} entries")
        for (w2, k), v in sorted(hits.items()):
            if w2 == w:
                print(f"    {k}: {v}")


def source(e) -> str:
    labels, kind = e["resource"]["labels"], e["resource"]["type"]
    if labels.get("service_name"):
        return labels["service_name"]
    if "reasoning_engine_id" in labels:
        return "agent runtime (gateway)" if labels["reasoning_engine_id"] == gw_engine else "agent runtime"
    return "agent gateway" if kind.endswith("Gateway") else "IAP audit"


def logs():
    flt = (
        f'timestamp>="{START}" AND (resource.labels.service_name=~"^{PREFIX}-" OR '
        + " OR ".join(f'resource.labels.reasoning_engine_id="{e}"' for e in engines)
        + f' OR resource.labels.gateway_name:"{PREFIX}-gw" OR protoPayload.serviceName="iap.googleapis.com"'
        + ")"
    )
    out, page = [], None
    while True:
        r = c.post(
            "https://logging.googleapis.com/v2/entries:list",
            json={"resourceNames": [f"projects/{PROJECT}"], "filter": flt, "pageSize": 1000, "pageToken": page},
        )
        r.raise_for_status()
        out += r.json().get("entries", [])
        page = r.json().get("nextPageToken")
        if not page:
            return out


def traces():
    out, page = [], None
    while True:
        p = {"startTime": START, "endTime": END, "view": "COMPLETE", "pageSize": 200}
        r = c.get(f"https://cloudtrace.googleapis.com/v1/projects/{PROJECT}/traces", params=p | ({"pageToken": page} if page else {}))
        r.raise_for_status()
        out += r.json().get("traces", [])
        page = r.json().get("nextPageToken")
        if not page:
            break
    keep = [t for t in out if any(x in json.dumps(t) for x in (f"{PREFIX}-", "recommend_agent", *engines))]
    return [s for t in keep for s in t.get("spans", [])]


def save(name, items):
    f = ROOT / ".lab" / name
    f.touch(mode=0o600)
    f.write_text(json.dumps(items))


entries = logs()
save("logs.json", entries)
print("== Cloud Logging")
scan(entries, lambda e: f"{source(e)} / {e['logName'].split('/')[-1]}")
spans = traces()
save("spans.json", spans)
print("== Cloud Trace")
scan(spans, lambda s: re.sub(r"[0-9a-f-]{16,}|\d{6,}", "ID", s.get("name", "?"))[:70])
print("label keys:", sorted({k for s in spans for k in s.get("labels", {})})[:60])
