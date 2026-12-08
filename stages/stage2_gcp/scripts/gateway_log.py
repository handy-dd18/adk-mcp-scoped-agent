"""Summarize what Agent Gateway and IAP logged.   python gateway_log.py START_TIME(UTC)"""
import collections
import json
import re
import subprocess
import sys

from idp_users import PROJECT

flt = (
    f'timestamp>="{sys.argv[1]}" AND (resource.type="networkservices.googleapis.com/Gateway" '
    'OR protoPayload.serviceName="iap.googleapis.com")'
)
d = json.loads(subprocess.check_output(
    ["gcloud", "logging", "read", flt, "--project", PROJECT, "--limit=1000", "--format=json"], text=True))
req, audit = collections.Counter(), collections.Counter()
for e in d:
    if "protoPayload" in e:
        p = e["protoPayload"]
        a = (p.get("authorizationInfo") or [{}])[0]
        md = json.dumps(p.get("metadata", {}))
        tool = re.search(r'"(?:mcp\.)?tool_?[nN]ame": ?"([^"]+)"', md)
        res = re.sub(r"\d{6,}", "N", p.get("resourceName", "")).replace(PROJECT, "PROJECT_ID")
        audit[(a.get("permission"), "granted" if a.get("granted") else "denied", res[-90:], tool and tool.group(1))] += 1
    else:
        h = e.get("httpRequest", {})
        host = re.sub(r"^https?://", "", h.get("requestUrl", "")).split("/")[0]
        req[(re.sub(r"-[a-z0-9]{10}-uc", "-HASH-uc", host), h.get("requestMethod"), h.get("status"))] += 1
print("gateway requests:")
for k, v in sorted(req.items(), key=str):
    print("  ", v, k)
print("IAP decisions:")
for k, v in sorted(audit.items(), key=str):
    print("  ", v, k)
