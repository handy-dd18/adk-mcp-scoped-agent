"""Stage 1: the token modes used on Google Cloud, with local keys in place of Identity Platform and KMS."""
import json
import time

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives.asymmetric.utils import Prehashed

from scoped_agent import idp
from scoped_agent.auth import AUD_LEARN, AUD_SHOP, AuthError
from scoped_agent.issuer import server as issuer
from scoped_agent.mcp_server.server import downstream_token
from scoped_agent.relay import server as relay
from scoped_agent.services.mock_services import build_app as build_services

RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)
EC = ec.generate_private_key(ec.SECP256R1())


def id_token(user, aud="proj", ttl=300):
    now = int(time.time())
    claims = {"iss": "https://securetoken.google.com/proj", "aud": aud, "sub": f"t-{user}", "iat": now, "exp": now + ttl}
    return jwt.encode(claims, RSA, algorithm="RS256")


def sign(digest):
    return EC.sign(digest, ec.ECDSA(Prehashed(hashes.SHA256())))


def client(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


@pytest.fixture(autouse=True)
def env(monkeypatch):
    pem = EC.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    monkeypatch.setenv("PROJECT_ID", "proj")
    monkeypatch.setenv("USER_PREFIX", "t-")
    monkeypatch.setenv("ISSUER_PUBLIC_KEY", pem.decode())
    monkeypatch.setattr(idp, "_id_token_key", lambda token: RSA.public_key())


async def get(path, token):
    async with client(build_services()) as c:
        return await c.get(path, headers={"Authorization": f"Bearer {token}"})


async def ask_issuer(token, aud=AUD_SHOP, scope="shop:usage.read"):
    async with client(issuer.build_app(sign)) as c:
        return await c.post("/token", headers={"Authorization": f"Bearer {token}"}, json={"audience": aud, "scope": scope})


async def test_id_token_passed_as_is_opens_both_services(monkeypatch):
    monkeypatch.setenv("SERVICE_TOKEN_MODE", "idp")
    t = id_token("user-a")
    assert (await get("/shop/me/usage", t)).json()["features_used"] == ["wishlist", "coupon"]
    assert (await get("/learn/me/usage", t)).status_code == 200


async def test_issued_token_opens_one_service_only(monkeypatch):
    monkeypatch.setenv("SERVICE_TOKEN_MODE", "issuer")
    raw = id_token("user-b")
    narrow = (await ask_issuer(raw)).json()["access_token"]
    claims = jwt.decode(narrow, options={"verify_signature": False})
    assert (claims["sub"], claims["aud"], claims["exp"] - claims["iat"]) == ("t-user-b", AUD_SHOP, 60)
    assert (await get("/shop/me/usage", narrow)).json()["features_used"] == ["search"]
    assert (await get("/learn/me/usage", narrow)).status_code == 401
    assert (await get("/shop/me/usage", raw)).status_code == 401


async def test_issuer_refusals():
    assert (await ask_issuer(id_token("user-c"))).status_code == 403  # no consent for ShopService
    assert (await ask_issuer(id_token("user-c"), AUD_LEARN, "learn:usage.read")).status_code == 200
    assert (await ask_issuer(id_token("user-a"), AUD_SHOP, "learn:usage.read")).status_code == 400
    for bad in (id_token("user-a", aud="other"), id_token("user-a", ttl=-5), "garbage"):
        assert (await ask_issuer(bad)).status_code == 401
    narrow = (await ask_issuer(id_token("user-a"))).json()["access_token"]
    assert (await ask_issuer(narrow)).status_code == 401  # an issued token cannot be swapped again


async def test_mcp_gets_its_downstream_token_from_the_issuer(monkeypatch):
    monkeypatch.setenv("DOWNSTREAM_MODE", "issuer")
    monkeypatch.setenv("ISSUER_URL", "http://test")
    factory = lambda **kw: httpx.AsyncClient(transport=httpx.ASGITransport(app=issuer.build_app(sign)), **kw)
    t = await downstream_token(id_token("user-a"), AUD_SHOP, "shop:usage.read", factory)
    assert idp.verify_issued_token(t, AUD_SHOP).user_id == "t-user-a"
    with pytest.raises(AuthError):
        await downstream_token(id_token("user-c"), AUD_SHOP, "shop:usage.read", factory)


async def test_relay_takes_user_id_from_the_token():
    seen = []

    def engine(req: httpx.Request):
        body = json.loads(req.content)
        seen.append(body)
        if body["class_method"] == "async_create_session":
            return httpx.Response(200, json={"output": {"id": "s1"}})
        if body["class_method"] == "async_get_session":
            return httpx.Response(400, json={})
        return httpx.Response(200, text=json.dumps({"content": {"parts": [{"text": "hello"}]}}) + "\n")

    app = relay.build_app("https://engine.invalid/v1/e", lambda: "x", httpx.MockTransport(engine))
    t = id_token("user-a")
    h = {"Authorization": f"Bearer {t}"}
    async with client(app) as c:
        r = await c.post("/ask", headers=h, json={"text": "hi", "user_id": "t-user-b"})
        assert r.json() == {"session_id": "s1", "tools": [], "text": "hello"}
        assert (await c.post("/ask", headers=h, json={"text": "hi", "session_id": "other"})).status_code == 404
        assert (await c.post("/ask", json={"text": "hi"})).status_code == 401
    assert {b["input"]["user_id"] for b in seen} == {"t-user-a"}
    assert seen[1]["input"]["state_delta"] == {"temp:access_token": t}
