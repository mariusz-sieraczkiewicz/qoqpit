"""The accounts plugin: who the kernel answers once signing in is required."""

import io
import json
import time
import urllib.request
from base64 import urlsafe_b64encode
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.hashes import SHA256
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from qoqpit.kernel.api.web import create_app
from qoqpit.kernel.core import Kernel

TEAM = "family.cloudflareaccess.com"
PUBLIC = {"host": "home.example.com", "user-agent": "Mozilla/5.0"}


def encoded(data: bytes) -> str:
    return urlsafe_b64encode(data).rstrip(b"=").decode()


def credential(key: rsa.RSAPrivateKey, **claims: Any) -> dict[str, str]:
    body = {"iss": f"https://{TEAM}", "aud": ["tag"], "exp": time.time() + 60} | claims
    signed = ".".join(
        encoded(json.dumps(part).encode()) for part in ({"alg": "RS256", "kid": "one"}, body)
    )
    signature = key.sign(signed.encode(), padding.PKCS1v15(), SHA256())
    return PUBLIC | {"cf-access-jwt-assertion": f"{signed}.{encoded(signature)}"}


def published_key(monkeypatch: pytest.MonkeyPatch) -> rsa.RSAPrivateKey:
    """A team's signing key, published where Cloudflare would publish it."""
    team = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    numbers = team.public_key().public_numbers()
    published = {
        "keys": [
            {
                "kid": "one",
                "kty": "RSA",
                "n": encoded(numbers.n.to_bytes(256)),
                "e": encoded(numbers.e.to_bytes(3)),
            }
        ]
    }
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda _request, **_: io.BytesIO(json.dumps(published).encode()),
    )
    return team


def test_only_a_signed_in_account_and_this_computers_programs_are_let_in(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    team = published_key(monkeypatch)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def call(client: TestClient, method: str, **params: Any) -> None:
        request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        assert "result" in client.post("/api/v1", json=request).json()

    with TestClient(
        create_app(Kernel(tmp_path), 7800),
        base_url="http://127.0.0.1:7800",
        client=("127.0.0.1", 50000),
    ) as client:
        assert client.get("/", headers=PUBLIC).status_code == 200  # not part of the default
        call(client, "kernel.plugins.enable", id="accounts")
        call(client, "kernel.settings.set", key="accounts.team", value=TEAM)
        call(client, "kernel.settings.set", key="accounts.audience", value="tag")
        accounts = json.dumps([{"email": "Anna@example.com"}])
        call(client, "kernel.settings.set", key="accounts.accounts", value=accounts)

        def status(headers: dict[str, str]) -> int:
            return client.get("/", headers=headers).status_code

        anna = credential(team, email="anna@example.com")
        assert status(anna) == 200
        assert status(PUBLIC) == 401
        assert status(credential(team, email="eve@example.com")) == 403
        assert status(credential(other, email="anna@example.com")) == 401
        assert status(credential(team, email="anna@example.com", exp=time.time() - 3600)) == 401
        assert status(credential(team, email="anna@example.com", aud=["else"])) == 401
        # Around Cloudflare: a browser on this computer, and a tunnel that renames the host.
        assert status({"user-agent": "Mozilla/5.0"}) == 401
        assert status({"cf-ray": "1"}) == 401
        # The sessions' own commands carry no credential.
        call(client, "kernel.plugins.list")

        with pytest.raises(WebSocketDisconnect), client.websocket_connect("/api/v1/ws"):
            pass
        with client.websocket_connect("/api/v1/ws", headers=anna) as websocket:
            websocket.send_json({"jsonrpc": "2.0", "id": 1, "method": "kernel.plugins.list"})
            assert "result" in websocket.receive_json()
