"""With accounts, a signed-in person sees and acts on only their own things."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from starlette.testclient import TestClient

from qoqpit.kernel.api.web import create_app
from qoqpit.kernel.core import Kernel
from qoqpit.kernel.harnesses import HARNESSES
from qoqpit.kernel.places import PLACES
from qoqpit.testing.places import FakePlace
from tests.messages import answering, key, place
from tests.test_accounts import TEAM, credential, published_key

CHANGED = "kernel.sessions.changed"


def rpc(method: str, params: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}


class Family:
    """A kernel with two accounts, and the calls each makes to it."""

    def __init__(self, client: TestClient, team: RSAPrivateKey) -> None:
        self.client = client
        self.anna = credential(team, email="anna@example.com", exp=2**40)
        self.ben = credential(team, email="ben@example.com", exp=2**40)
        self.done({}, "kernel.plugins.enable", id="accounts")
        self.done({}, "kernel.settings.set", key="accounts.team", value=TEAM)
        self.done({}, "kernel.settings.set", key="accounts.audience", value="tag")
        self.listed(["anna@example.com", "ben@example.com"])

    def listed(self, emails: list[str]) -> None:
        accounts = json.dumps([{"email": email} for email in emails])
        self.done({}, "kernel.settings.set", key="accounts.accounts", value=accounts)

    def answered(self, headers: dict[str, str], method: str, **params: Any) -> dict[str, Any]:
        request = rpc(method, params)
        found: dict[str, Any] = self.client.post("/api/v1", json=request, headers=headers).json()
        return found

    def done(self, headers: dict[str, str], method: str, **params: Any) -> Any:
        found = self.answered(headers, method, **params)
        assert "result" in found, found
        return found["result"]

    def refused(self, headers: dict[str, str], method: str, **params: Any) -> str:
        message: str = self.answered(headers, method, **params)["error"]["message"]
        return message

    def start(self, headers: dict[str, str], name: str) -> str:
        params = {"harness": "fake", "place": "local", "folder": "/work", "name": name}
        id: str = self.done(headers, "kernel.sessions.create", **params)["id"]
        return id

    def sessions(self, headers: dict[str, str]) -> list[str]:
        return [each["id"] for each in self.done(headers, "kernel.sessions.list")["sessions"]]

    def notes(self, headers: dict[str, str]) -> list[str]:
        return [each["title"] for each in self.done(headers, "kernel.notes.list")["notes"]]

    def theme(self, headers: dict[str, str]) -> str:
        found: str = self.done(headers, "kernel.settings.get", key="kernel.theme")["value"]
        return found


@pytest.fixture
def local() -> FakePlace:
    return place()


@pytest.fixture
def family(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, local: FakePlace) -> Iterator[Family]:
    team = published_key(monkeypatch)
    kernel = Kernel(tmp_path)
    kernel.contributions.add(HARNESSES, "test", answering())
    kernel.contributions.add(PLACES, "test", local)
    with TestClient(
        create_app(kernel, 7800), base_url="http://127.0.0.1:7800", client=("127.0.0.1", 50000)
    ) as client:
        yield Family(client, team)


def test_each_account_sees_and_acts_on_only_its_own_sessions_and_notes(
    family: Family, local: FakePlace
) -> None:
    anna, ben, done, refused = family.anna, family.ben, family.done, family.refused
    first = family.start(anna, "Anna's")
    second = family.start(ben, "Ben's")
    done(anna, "kernel.notes.create", title="Anna's plan", content="<p>a</p>")
    done(ben, "kernel.notes.create", title="Ben's plan", content="<p>b</p>")
    group = done(ben, "kernel.sessionGroups.create", name="Mine", sessions=[second])["id"]

    assert (family.sessions(anna), family.sessions(ben)) == ([first], [second])
    assert (family.notes(anna), family.notes(ben)) == (["Anna's plan"], ["Ben's plan"])
    assert refused(anna, "kernel.sessions.get", id=second) == "Unknown session"
    assert refused(ben, "kernel.sessions.end", id=first) == "Unknown session"
    assert refused(ben, "kernel.notes.get", id="anna-s-plan") == "Unknown note"
    assert refused(anna, "kernel.sessionGroups.dissolve", id=group) == "Unknown group"
    units = done(anna, "kernel.sessionGroups.list")["units"]
    assert units == [{"session": first, "group": None}]

    # A page hears only of its own person's things.
    with family.client.websocket_connect("/api/v1/ws", headers=ben) as page:
        page.send_json(rpc("kernel.subscribe", {"topics": [CHANGED]}))
        assert "result" in page.receive_json()
        done(anna, "kernel.sessions.rename", id=first, name="Still Anna's")
        done(ben, "kernel.sessions.rename", id=second, name="Still Ben's")
        assert page.receive_json()["params"]["payload"]["id"] == second

    # A session's commands, on this computer with no sign-in, reach what its owner does.
    command = {"qoqpit-session-key": key(local, second)}
    assert family.sessions(command) == [second]
    assert done(command, "kernel.messages.peers", session=second) == {"peers": []}
    assert refused(command, "kernel.messages.send", key=key(local, second), to=first, text="Hi")


def test_personal_settings_are_each_persons_own_and_the_first_account_keeps_what_it_has(
    family: Family,
) -> None:
    anna, ben, done = family.anna, family.ben, family.done
    first = family.start(anna, "Anna's")
    done(anna, "kernel.settings.set", key="kernel.theme", value="dark")
    assert (family.theme(anna), family.theme(ben)) == ("dark", "system")
    done(ben, "kernel.settings.set", key="kernel.theme", value="light")
    assert (family.theme(anna), family.theme(ben)) == ("dark", "light")

    # However the list of accounts is ordered later.
    family.listed(["ben@example.com", "anna@example.com"])
    assert (family.sessions(anna), family.sessions(ben)) == ([first], [])
    assert (family.theme(anna), family.theme(ben)) == ("dark", "light")
