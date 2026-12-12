"""The Mail kind: offered once its plugin is on, and its command only reads."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from qoqpit.kernel.core import Kernel
from qoqpit.kernel.plugins import BUILT_IN

pytestmark = pytest.mark.anyio

COMMAND = BUILT_IN / "mail" / "agents" / "mail" / "mail.py"

STAND_IN = """\
#!{python}
import json, sys
arguments = sys.argv[1:]
with open({calls!r}, "a") as calls:
    calls.write(json.dumps(arguments) + "\\n")
if "account" in arguments:
    print(json.dumps([{{"name": "home"}}, {{"name": "work"}}]))
elif "envelope" in arguments:
    day = "02" if "--account=work" in arguments else "01"
    print(json.dumps([{{"id": "7", "date": f"2026-03-{{day}} 10:00+00:00", "subject": "Water",
                        "from": {{"name": None, "addr": "a@example.test"}}, "flags": []}}]))
else:
    print("Pay by Friday.")
"""


async def test_the_mail_kind_is_offered_once_its_plugin_is_on() -> None:
    kernel = Kernel()
    async with kernel.running():
        before = await kernel.call("kernel.agentKinds.list")
        await kernel.call("kernel.plugins.enable", {"id": "mail"})
        kind = await kernel.call("kernel.agentKinds.get", {"id": "mail"})

    assert "mail" not in [each["id"] for each in before["agentKinds"]]
    assert (kind["state"], kind["files"]) == ("ready", ["mail.py"])


def test_all_mailboxes_are_searched_at_once_and_a_mail_is_read_unmarked(tmp_path: Path) -> None:
    calls = tmp_path / "calls"
    program = tmp_path / "himalaya"
    program.write_text(STAND_IN.format(python=sys.executable, calls=str(calls)))
    program.chmod(0o755)
    environment = {**os.environ, "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}

    def mail(*arguments: str) -> str:
        command = [sys.executable, str(COMMAND), *arguments]
        done = subprocess.run(command, env=environment, capture_output=True, text=True, check=True)
        return done.stdout

    found = json.loads(mail("search", "--subject", "water bill", "--after", "2026-01-01"))
    text = mail("read", "work", "7")

    assert [each["mailbox"] for each in found["mails"]] == ["work", "home"]
    assert text == "Pay by Friday.\n"
    made = [json.loads(line) for line in calls.read_text().splitlines()]
    assert made[1][-6:] == ["--", "subject", "water\\ bill", "and", "after", "2026-01-01"]
    assert made[-1][:3] == ["message", "read", "--preview"]
