"""Skills: a new session, of any kind or none, is given those turned on and nothing of one
turned off, and a resumed one keeps what it started with."""

from pathlib import Path

import pytest

from qoqpit.kernel.plugins import BUILT_IN
from qoqpit.testing.places import FakePlace
from tests.sessions import create, running
from tests.test_session_kinds import Noting, end_agent, handed

pytestmark = pytest.mark.anyio

SKILLS = BUILT_IN / "skills" / "skills"
MOCKUPS = "skills.skill.mockups"


def folder(skill: str) -> dict[str, bytes]:
    """The files a session is handed of a built-in skill."""
    return {
        f"reference/skills/{skill}/{path.name}": path.read_bytes()
        for path in (SKILLS / skill).iterdir()
    }


async def test_a_new_session_is_given_the_skills_turned_on_only(tmp_path: Path) -> None:
    harness, place = Noting(), FakePlace()
    async with running(tmp_path, harness, place, skills=True) as kernel:
        listed = (await kernel.call("kernel.skills.list"))["skills"]
        both = await create(kernel)
        await end_agent(harness, place, both)
        await kernel.settings.write(MOCKUPS, value=False)
        one = await create(kernel, kind="issue-analyst")
        resumed = await kernel.call("kernel.sessions.resume", {"id": both["id"]})

    assert [(s["id"], s["label"], s["setting"], s["on"]) for s in listed] == [
        ("mockups", "Mockups", MOCKUPS, True),
        ("task-register", "Task register", "skills.skill.taskRegister", True),
    ]
    first, second, again = (request.instructions or "" for request in harness.requests)
    assert handed(place, both["id"]) == {
        "instructions.md": first.encode(),
        **folder("mockups"),
        **folder("task-register"),
    }
    assert first.startswith("## Skills\n\nThese skills are in your reference material")
    assert "- Mockups (`skills/mockups/SKILL.md`): Draws realistic" in first
    assert "- Task register (`skills/task-register/SKILL.md`): Keeps a task" in first
    assert (resumed["state"], again) == ("idle", first)

    given = handed(place, one["id"])
    assert second.startswith("You are the person's analyst.")
    assert "- Task register (`skills/task-register/SKILL.md`)" in second
    assert "- Mockups" not in second
    assert "skills/mockups" not in second
    assert folder("task-register").items() <= given.items()
    assert not any("skills/mockups" in name for name in given)
