"""Every implementation of a skill runs the same contract suite."""

import pytest

from qoqpit.kernel.plugins import BUILT_IN
from qoqpit.kernel.skills import FILE, MarkdownSkill, Skill
from qoqpit.testing.skills import FakeSkill, SkillContract


class TestFakeSkill(SkillContract):
    @pytest.fixture
    def skill(self) -> Skill:
        return FakeSkill()


class TestTheBuiltInSkills(SkillContract):
    @pytest.fixture(params=["task-register", "mockups"])
    def skill(self, request: pytest.FixtureRequest) -> Skill:
        return MarkdownSkill.read(BUILT_IN / "skills" / "skills" / request.param / FILE)
