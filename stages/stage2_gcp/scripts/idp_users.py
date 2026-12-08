"""Test users in Identity Platform (mock people, example.com addresses).

  python idp_users.py create   # create user-a/b/c with random passwords (saved in .lab/, git-ignored)
  python idp_users.py claims   # sign in and print the ID token claims; check custom claims and token exchange
  python idp_users.py delete   # delete only the users created here
"""
import json
import os
import pathlib
import secrets
import subprocess
import sys

import httpx
import jwt

ROOT = pathlib.Path(__file__).resolve().parents[3]
for line in (ROOT / ".env").read_text().splitlines():
    k, _, v = line.partition("=")
    os.environ.setdefault(k, v)
PROJECT, PREFIX = os.environ["PROJECT_ID"], os.environ["PREFIX"]
STORE = ROOT / ".lab" / "users.json"
IDT = "https://identitytoolkit.googleapis.com"
JWKS = "https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com"
USERS = ["user-a", "user-b", "user-c"]


def admin() -> httpx.Client:
    token = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()
    return httpx.Client(
        headers={"Authorization": f"Bearer {token}", "x-goog-user-project": PROJECT}, timeout=30
    )


def api_key(c: httpx.Client) -> str:
    r = c.get(f"{IDT}/admin/v2/projects/{PROJECT}/config")
    r.raise_for_status()
    return r.json()["client"]["apiKey"]


def sign_in(key: str, user: str) -> dict:
    u = json.loads(STORE.read_text())[user]
    r = httpx.post(
        f"{IDT}/v1/accounts:signInWithPassword",
        params={"key": key},
        json={"email": u["email"], "password": u["password"], "returnSecureToken": True},
    )
    r.raise_for_status()
    return r.json()


def verify(token: str) -> dict:
    """Signature (RS256, public JWKS), audience, issuer and expiry."""
    key = jwt.PyJWKClient(JWKS).get_signing_key_from_jwt(token).key
    return jwt.decode(
        token, key, algorithms=["RS256"], audience=PROJECT, issuer=f"https://securetoken.google.com/{PROJECT}"
    )


def mask(x) -> str:
    return json.dumps(x, indent=1, ensure_ascii=False).replace(PROJECT, "PROJECT_ID")


def create():
    STORE.parent.mkdir(mode=0o700, exist_ok=True)
    users = json.loads(STORE.read_text()) if STORE.exists() else {}
    with admin() as c:
        for u in USERS:
            if u in users:
                continue
            rec = {
                "uid": f"{PREFIX}-{u}",
                "email": f"{PREFIX}-{u}@example.com",
                "password": secrets.token_urlsafe(24),
            }
            r = c.post(
                f"{IDT}/v1/projects/{PROJECT}/accounts",
                json={"localId": rec["uid"], "email": rec["email"], "password": rec["password"]},
            )
            r.raise_for_status()
            users[u] = rec
            STORE.write_text(json.dumps(users))
            STORE.chmod(0o600)
            print("created", rec["uid"])


def claims():
    with admin() as c:
        key = api_key(c)
        s = sign_in(key, "user-a")
        print("header:", {k: v for k, v in jwt.get_unverified_header(s["idToken"]).items() if k != "kid"})
        before = verify(s["idToken"])
        print("claims:", mask(before))
        print("lifetime:", before["exp"] - before["iat"], "s")

        uid = before["sub"]
        r = c.post(
            f"{IDT}/v1/projects/{PROJECT}/accounts:update",
            json={"localId": uid, "customAttributes": json.dumps({"svc_scopes": ["shop:usage.read"]})},
        )
        r.raise_for_status()
        print("old token after setting a custom claim:", verify(s["idToken"]).get("svc_scopes"))
        after = verify(sign_in(key, "user-a")["idToken"])
        print("new token:", after.get("svc_scopes"), "/ aud unchanged:", after["aud"] == before["aud"])
        c.post(
            f"{IDT}/v1/projects/{PROJECT}/accounts:update", json={"localId": uid, "customAttributes": "{}"}
        ).raise_for_status()

        r = httpx.post(
            "https://securetoken.googleapis.com/v1/token",
            params={"key": key},
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                "subject_token": s["idToken"],
                "subject_token_type": "urn:ietf:params:oauth:token-type:id_token",
                "audience": "shop-service",
            },
        )
        print("token exchange grant:", r.status_code, r.json().get("error", {}).get("message"))


def delete():
    users = json.loads(STORE.read_text())
    with admin() as c:
        for u, rec in list(users.items()):
            assert rec["uid"].startswith(f"{PREFIX}-")
            c.post(f"{IDT}/v1/projects/{PROJECT}/accounts:delete", json={"localId": rec["uid"]}).raise_for_status()
            del users[u]
            STORE.write_text(json.dumps(users))
            print("deleted", rec["uid"])


if __name__ == "__main__":
    {"create": create, "claims": claims, "delete": delete}[sys.argv[1]]()
