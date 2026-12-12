"""Skills: the contract, and the declarative way to give one, a folder with a `SKILL.md`.

A skill is how to do one kind of work, which any session may be given, whatever its kind of
agent. As files it is a folder: a `SKILL.md` with a front matter between `---` lines, then
the instructions, and beside it the files those instructions use.

    task-register/
        SKILL.md
        flow.py

    ---
    name: task-register
    description: Keep a task register in a note. Use when the person asks for one.
    ---
    Read the note first...

`name`, the skill's id, is the folder's name; `description` says what it does and when to
use it, in one line. A session is handed the whole folder; its instructions name the other
files by paths relative to it.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

from qoqpit.kernel.agent_kinds import front_matter, reference_files
from qoqpit.kernel.kinds import Kind

ID = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
FILE = "SKILL.md"
"""A skill's instructions, at the top of its folder."""
FIELDS = ("name", "description")


@runtime_checkable
class Skill(Protocol):
    """A skill. `id` is lowercase letters and digits in words joined by single dashes,
    starting with a letter; `description` is one non-empty line saying what it does and
    when to use it. `files` returns the same files every time: the skill's folder by paths
    relative to it, its `SKILL.md` among them."""

    @property
    def id(self) -> str: ...

    @property
    def description(self) -> str: ...

    async def files(self) -> Mapping[str, bytes]: ...


def label(id: str) -> str:
    """The skill's name as the person reads it: `task-register` is Task register."""
    return id.replace("-", " ").capitalize()


@dataclass(frozen=True)
class MarkdownSkill:
    id: str
    description: str
    folder: Mapping[str, bytes] = field(default_factory=dict)

    async def files(self) -> Mapping[str, bytes]:
        return self.folder

    @classmethod
    def read(cls, path: Path) -> "MarkdownSkill":
        """Read the skill whose `SKILL.md` is `path`; raise ValueError, naming the file, when
        it is not a valid skill."""
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError) as error:
            raise ValueError(f"{path}: {error}") from None
        if path.name != FILE:
            raise ValueError(f"{path}: a skill's instructions are its folder's {FILE}")
        fields, text = front_matter(path, lines, FIELDS)
        id = fields.get("name", "")
        if not ID.fullmatch(id) or id != path.parent.name:
            raise ValueError(f"{path}: its name is its folder's, a skill id, not {id!r}")
        if not fields.get("description"):
            raise ValueError(f"{path}: the front matter has no description")
        if not text:
            raise ValueError(f"{path}: no instructions after the front matter")
        return cls(id, fields["description"], reference_files(path))


SKILLS: Kind[Skill] = Kind("skills", Skill, lambda skill: skill.id, MarkdownSkill.read)
