"""Whose each thing is: with accounts, a signed-in person sees and acts on only their own
sessions and plain terminals, notes and groups, and keeps their own personal settings.

Who asks is held for the length of a request (`viewing`), so that whatever the request
reaches in the kernel knows it. Nobody in particular sees everything, as before there were
accounts: the kernel's own work, a program on this computer that names no session, and
every request while no sign-in is required.

The first account owns what no other account made, which is everything from before there
were accounts, so only the other accounts' things are written down, in `owners.json` of the
data directory. The first account's e-mail is written there when anyone first signs in and
stays, so that changing the list of accounts later hands nobody the things of another.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, Literal

import anyio

from qoqpit.kernel.data import DataWriter, KeptFiles, read_json

OWNERS = "owners.json"

ThingKind = Literal["session", "note", "group", "terminal"]
"""`session` holds the ids of sessions, side chats and plain terminals; `terminal` the
names of the terminals started apart from them."""


@dataclass(frozen=True)
class Viewer:
    """Who asks, or whose a thing is."""

    account: str | None
    """The account's e-mail; None for the first account."""


FIRST = Viewer(None)

_viewer: ContextVar[Viewer | None] = ContextVar("viewer", default=None)


def viewer() -> Viewer | None:
    """Who asks now; None for nobody in particular, who sees everything. A plugin whose
    things are each account's own keeps the `account` of whoever made one and gives it only
    to them: the kernel does this for its own things, not for a plugin's."""
    return _viewer.get()


@contextmanager
def viewing(who: Viewer | None) -> Iterator[None]:
    """Answer as `who` until the context ends, in the tasks started in it too."""
    token = _viewer.set(who)
    try:
        yield
    finally:
        _viewer.reset(token)


class Owners:
    def __init__(self, data: Path | None, writer: DataWriter) -> None:
        self.data, self.writer = data, writer
        kept = {} if data is None else read_json(data / OWNERS)
        first = kept.get("first")
        self.first = first if isinstance(first, str) else None
        self.things: dict[str, dict[str, str]] = {
            kind: {id: who for id, who in found.items() if isinstance(who, str)}
            for kind, found in kept.items()
            if isinstance(found, dict)
        }
        self._lock = anyio.Lock()

    async def signed_in(self, account: str, first: str) -> Viewer:
        """The viewer an account signed in as; `first` is the first of the accounts now."""
        if self.first is None:
            async with self._lock:
                if self.first is None:
                    await self._keep(first, self.things)
        return FIRST if account == self.first else Viewer(account)

    def owner(self, id: str, *kinds: ThingKind) -> Viewer:
        """Whose the thing is, looked up as each of `kinds` in turn."""
        for kind in kinds:
            if (account := self.things.get(kind, {}).get(id)) is not None:
                return Viewer(account)
        return FIRST

    def sees(self, who: Viewer | None, id: str, *kinds: ThingKind) -> bool:
        return who is None or self.owner(id, *kinds) == who

    async def claim(self, kind: ThingKind, id: str, *, like: str | None = None) -> str:
        """Note down whose a new thing is, before anyone can learn of it, and give its id:
        the one who asks, or with `like`, whose the session `like` is."""
        who = viewer() if like is None else self.owner(like, "session")
        account = None if who is None else who.account
        async with self._lock:
            found = dict(self.things.get(kind, {}))
            if found.get(id) != account:
                if account is None:
                    del found[id]
                else:
                    found[id] = account
                await self._keep(self.first, {**self.things, kind: found})
        return id

    async def _keep(self, first: str | None, things: dict[str, dict[str, str]]) -> None:
        content: dict[str, Any] = {"first": first, **things}

        def accept(_: None) -> None:
            self.first, self.things = first, things

        def write(data: Path, files: KeptFiles) -> None:
            files.json(data / OWNERS, content)

        if self.data is None:
            accept(None)
        else:
            await self.writer.commit(partial(write, self.data), accept=accept)
