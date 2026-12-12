"""The contract tests every skill passes, and a fake skill.

An implementation runs the suite by naming itself in a subclass:

    class TestMySkill(SkillContract):
        @pytest.fixture
        def skill(self) -> Skill:
            return MySkill()

The suite knows only the contract: `Skill` and the kernel's public API.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import PurePosixPath

import pytest

from qoqpit.kernel.core import Kernel
from qoqpit.kernel.skills import FILE, ID, SKILLS, Skill


@dataclass(frozen=True)
class FakeSkill:
    id: str = "fake-work"
    description: str = "Does fake work, for tests. Use when a test needs a skill."
    folder: Mapping[str, bytes] = field(
        default_factory=lambda: {FILE: b"Do the fake work.\n", "tools/run.py": b"print(1)\n"}
    )

    async def files(self) -> Mapping[str, bytes]:
        return self.folder


class SkillContract:
    @pytest.fixture
    def skill(self) -> Skill:
        raise NotImplementedError("a subclass names the implementation in this fixture")

    @pytest.fixture
    def anyio_backend(self) -> str:
        return "asyncio"

    @pytest.mark.anyio
    async def test_it_is_a_skill_with_its_instructions_inside_its_folder(
        self, skill: Skill
    ) -> None:
        files = dict(await skill.files())

        assert isinstance(skill, Skill)
        assert ID.fullmatch(skill.id)
        assert skill.description.strip()
        assert "\n" not in skill.description
        assert files[FILE].strip()
        for name, data in files.items():
            path = PurePosixPath(name)
            assert isinstance(data, bytes)
            assert not path.is_absolute()
            assert ".." not in path.parts
        assert dict(await skill.files()) == files

    @pytest.mark.anyio
    async def test_the_public_api_lists_it_on_once_contributed(self, skill: Skill) -> None:
        kernel = Kernel()
        kernel.contributions.add(SKILLS, "contract", skill)

        listed = (await kernel.call("kernel.skills.list"))["skills"]

        (info,) = (item for item in listed if item["id"] == skill.id)
        assert (info["plugin"], info["description"], info["on"]) == (
            "contract",
            skill.description,
            True,
        )
        assert info["setting"].startswith("contract.skill.")
