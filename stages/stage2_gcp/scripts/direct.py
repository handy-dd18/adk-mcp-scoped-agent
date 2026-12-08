"""Send user tokens straight to the services and the issuer (no agent). Prints status codes only.

  SHOP_URL, LEARN_URL, ISSUER_URL are required.   python direct.py [expiry]
"""
import os
import sys
import time

import httpx
import jwt
from measure_common import caller, login

me, tokens = caller(), login()
S = {"shop": os.environ["SHOP_URL"] + "/shop/me/usage", "learn": os.environ["LEARN_URL"] + "/learn/me/usage"}


def h(token):
    return {"X-Serverless-Authorization": f"Bearer {me}", "Authorization": f"Bearer {token}"}


def issue(token, aud="shop-service", scope="shop:usage.read"):
    return httpx.post(os.environ["ISSUER_URL"] + "/token", headers=h(token), json={"audience": aud, "scope": scope}, timeout=30)


def get(name, token):
    return httpx.get(S[name], headers=h(token), timeout=30)


a = tokens["user-a"]
for n in S:
    print(f"ID token -> {n}:", get(n, a).status_code)
r = issue(a)
narrow = r.json()["access_token"]
c = jwt.decode(narrow, options={"verify_signature": False})
print("issued token:", {k: c[k] for k in ("iss", "sub", "aud", "scope")}, "lifetime", c["exp"] - c["iat"])
for n in S:
    print(f"issued token (shop) -> {n}:", get(n, narrow).status_code)
print("issued token -> issuer:", issue(narrow).status_code)
print("user-c asks for shop (no consent):", issue(tokens["user-c"]).status_code, issue(tokens["user-c"]).json())
print("shop audience with the learn scope:", issue(a, scope="learn:usage.read").status_code)
if "expiry" in sys.argv:
    time.sleep(max(0, c["exp"] - time.time()) + 3)
    print("issued token after expiry -> shop:", get("shop", narrow).status_code)
