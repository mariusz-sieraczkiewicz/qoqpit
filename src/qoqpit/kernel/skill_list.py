"""The skills the plugins give, each turned on or off for the whole Qoqpit by a switch of its
own, and what a new session is given of those turned on: their files in its reference
material, under `skills/<id>/`, and a guide to them in its instructions.

A skill's switch is the setting `<plugin>.skill.<id in camel case>` of the plugin that gives
it, on its Settings page, on until the person turns it off; the kernel declares it when the
skill is given and drops it when the skill is withdrawn. A change applies to new
conversations: a session keeps what it started with (`session_kinds.py`).
"""

import logging
from dataclasses import dataclass

from qoqpit.kernel.api.table import ApiModel, Namespace, NoParams
from qoqpit.kernel.kinds import Contributions
from qoqpit.kernel.settings import Setting, Settings
from qoqpit.kernel.skills import FILE, SKILLS, Skill, label

log = logging.getLogger(__name__)

FOLDER = "skills"
"""The folder of a session's reference material that holds its skills, one folder each."""
GUIDE = (
    "## Skills\n\n"
    "These skills are in your reference material, each in a folder of its own. Before you do "
    f"the work a skill is for, read its `{FILE}` and follow it; the files it names are beside "
    "it.\n\n"
)


class SkillInfo(ApiModel):
    id: str
    label: str
    """Its name as the person reads it."""
    description: str
    """What it does and when to use it."""
    plugin: str
    """The plugin that gives it."""
    setting: str
    """The key of its switch."""
    on: bool
    """Whether a new session is given it."""


class SkillList(ApiModel):
    skills: list[SkillInfo]


@dataclass(frozen=True)
class Given:
    skill: Skill
    plugin: str
    switch: Setting[bool]


def switch(skill: Skill) -> Setting[bool]:
    """The skill's switch, before its plugin is named as its owner."""
    first, *rest = skill.id.split("-")
    return Setting(
        name="skill." + first + "".join(word.capitalize() for word in rest),
        value_type=bool,
        default=True,
        label=label(skill.id),
        description=f"{skill.description} A change applies to new conversations.",
    )


class Skills:
    """Every skill the enabled plugins give, with its switch."""

    def __init__(self, contributions: Contributions, settings: Settings) -> None:
        self._contributions = contributions
        self._settings = settings
        self._given: dict[str, Given] = {}
        contributions.listen(SKILLS, self._changed)

    def _changed(self, id: str) -> None:
        contribution = self._contributions.of(SKILLS).get(id)
        gone = self._given.pop(id, None)
        if gone is not None:
            self._settings.withdraw(gone.switch.key)
        if contribution is None:
            return
        plugin = contribution.plugin
        try:
            declared = self._settings.declare(plugin, switch(contribution.implementation))
        except ValueError as error:
            log.warning("the skill %s of %s has no switch and is not given: %s", id, plugin, error)
            return
        self._given[id] = Given(contribution.implementation, plugin, declared)

    def listed(self) -> list[SkillInfo]:
        return [
            SkillInfo(
                id=id,
                label=given.switch.label,
                description=given.skill.description,
                plugin=given.plugin,
                setting=given.switch.key,
                on=self._settings.value(given.switch),
            )
            for id, given in sorted(self._given.items())
        ]

    async def material(self) -> tuple[str, dict[str, bytes]]:
        """The guide to the skills turned on, for a session's instructions, and their files by
        their paths in its reference material; nothing while none is on."""
        lines, files = [], {}
        for id, given in sorted(self._given.items()):
            if not self._settings.value(given.switch):
                continue
            for name, data in (await given.skill.files()).items():
                files[f"{FOLDER}/{id}/{name}"] = data
            path = f"{FOLDER}/{id}/{FILE}"
            lines.append(f"- {given.switch.label} (`{path}`): {given.skill.description}")
        return (GUIDE + "\n".join(lines) + "\n" if lines else ""), files


def declare(kernel: Namespace, skills: Skills) -> None:
    @kernel.method("skills.list")
    async def list_skills(_params: NoParams) -> SkillList:
        """Every skill the plugins give, whether a new session is given it and the setting
        that turns it on or off."""
        return SkillList(skills=skills.listed())
