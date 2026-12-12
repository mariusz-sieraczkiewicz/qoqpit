"""What each method and event of the kernel names, and so who may see it and act on it:
the one place that keeps a signed-in person to their own things (ownership.py).

A method or event that names a session, note or group of another is answered as if there
were no such thing, and lists and arrangements leave the others' things out. A plugin's
method is bound the same way through the kernel's methods it calls.
"""

from collections.abc import Awaitable, Callable, Mapping
from contextlib import suppress
from functools import partial
from typing import TYPE_CHECKING, Any

from qoqpit.kernel.api.table import INVALID_PARAMS, ApiModel, RpcError
from qoqpit.kernel.ownership import Owners, ThingKind, Viewer, viewer
from qoqpit.kernel.request_guards import Account
from qoqpit.kernel.session_records import refused

if TYPE_CHECKING:
    from qoqpit.kernel.core import Kernel

SESSION_KEY = "qoqpit-session-key"
"""The header in which a session's commands give its message key, so that they reach what
its owner reaches."""

Kinds = tuple[ThingKind, ...]
SESSION: Kinds = ("session",)
NOTE: Kinds = ("note",)
GROUP: Kinds = ("group",)
TERMINAL: Kinds = ("terminal", "session")

NAMED: dict[str, dict[str, Kinds]] = {
    "sessions": {"id": SESSION, "group": GROUP},
    "sideChats": {"id": SESSION},
    "usage": {"id": SESSION},
    "plainTerminals": {"id": SESSION, "beside": SESSION, "group": GROUP},
    "terminals": {"name": TERMINAL},
    "notes": {"id": NOTE, "note": NOTE, "session": SESSION},
    "noteGroups": {"id": GROUP, "group": GROUP, "before": GROUP, "note": NOTE, "notes": NOTE},
    "sessionGroups": {
        "id": GROUP,
        "group": GROUP,
        "before": ("group", "session"),
        "session": SESSION,
        "sessions": SESSION,
    },
    "messages": {"session": SESSION, "to": SESSION},
    "wakes": {"session": SESSION},
    "pages": {"session": SESSION},
}
"""For the kernel's methods of each namespace: the parameters that name a thing, and what
kind of thing each names."""
NEW_ID = frozenset({"kernel.notes.create"})
"""Methods whose `id` names a thing still to be made."""
UNKNOWN: dict[ThingKind, str] = {
    "session": "Unknown session",
    "note": "Unknown note",
    "group": "Unknown group",
    "terminal": "Unknown terminal",
}

LISTS: dict[str, tuple[str, Kinds, str]] = {
    "kernel.sessions.list": ("sessions", SESSION, "id"),
    "kernel.sideChats.list": ("sideChats", SESSION, "session"),
    "kernel.plainTerminals.list": ("terminals", SESSION, "id"),
    "kernel.terminals.list": ("terminals", TERMINAL, "name"),
    "kernel.notes.list": ("notes", NOTE, "id"),
    "kernel.messages.peers": ("peers", SESSION, "id"),
    "kernel.usage.list": ("sessions", SESSION, "session"),
}
"""Lists a method answers with: the field, what it lists, and the field naming each."""

EVENTS: dict[str, tuple[str, Kinds]] = {
    "kernel.sessions.changed": ("id", SESSION),
    "kernel.sessions.removed": ("id", SESSION),
    "kernel.sessions.changes.changed": ("id", SESSION),
    "kernel.sessions.chat.changed": ("session", SESSION),
    "kernel.sideChats.changed": ("session", SESSION),
    "kernel.usage.changed": ("session", SESSION),
    "kernel.messages.changed": ("recipient", SESSION),
    "kernel.pages.moves": ("session", SESSION),
    "kernel.plainTerminals.changed": ("id", SESSION),
    "kernel.plainTerminals.removed": ("id", SESSION),
    "kernel.terminals.changed": ("name", TERMINAL),
    "kernel.terminals.resized": ("name", TERMINAL),
    "kernel.notes.removed": ("id", NOTE),
}
"""Events about one thing: the field of the payload that names it."""


def note_groups(owners: Owners, who: Viewer, payload: Mapping[str, Any]) -> dict[str, Any]:
    groups, loose = [], [id for id in payload["loose"] if owners.sees(who, id, "note")]
    for group in payload["groups"]:
        notes = [id for id in group["notes"] if owners.sees(who, id, "note")]
        if owners.sees(who, group["id"], "group"):
            groups.append({**group, "notes": notes})
        else:
            loose += notes
    return {"groups": groups, "loose": loose}


def session_groups(owners: Owners, who: Viewer, payload: Mapping[str, Any]) -> dict[str, Any]:
    units: list[dict[str, Any]] = []
    for unit in payload["units"]:
        if (group := unit["group"]) is None:
            if owners.sees(who, unit["session"], "session"):
                units.append(unit)
            continue
        mine = [id for id in group["sessions"] if owners.sees(who, id, "session")]
        if owners.sees(who, group["id"], "group"):
            units.append({**unit, "group": {**group, "sessions": mine}})
        else:
            units += [{"session": id, "group": None} for id in mine]
    return {"units": units}


ARRANGED = {
    "kernel.noteGroups.changed": note_groups,
    "kernel.noteGroups.list": note_groups,
    "kernel.sessionGroups.changed": session_groups,
    "kernel.sessionGroups.list": session_groups,
}


def event_view(
    owners: Owners, topic: str, payload: dict[str, Any], who: Viewer
) -> dict[str, Any] | None:
    """The event's payload as `who` is to receive it, the same object when unchanged; None
    for an event that is not theirs."""
    if topic in EVENTS:
        field, kinds = EVENTS[topic]
        return payload if owners.sees(who, payload[field], *kinds) else None
    if topic == "kernel.notes.changed":
        return payload if owners.sees(who, payload["note"]["id"], "note") else None
    if (arranged := ARRANGED.get(topic)) is None:
        return payload
    shown = arranged(owners, who, payload)
    return payload if shown == payload else shown


def _require_own(owners: Owners, who: Viewer, method: str, arguments: ApiModel) -> None:
    """Refuse a method that names a thing of another."""
    named = NAMED.get(method.split(".")[1], {})
    given = arguments.model_dump(mode="json", include=set(named)) if named else {}
    for name, value in given.items():
        if value is None or (name == "id" and method in NEW_ID):
            continue
        for id in value if isinstance(value, list) else [value]:
            if not owners.sees(who, id, *named[name]):
                raise RpcError(INVALID_PARAMS, UNKNOWN[named[name][0]], {"id": id})


def _require_own_place(kernel: "Kernel", who: Viewer, arguments: ApiModel) -> None:
    """Refuse to delete a place with the sessions of another, which would end them."""
    given = arguments.model_dump()
    if given.get("end_sessions") and any(
        record.place == given["id"] and not kernel.sessions.owners.sees(who, record.id, "session")
        for record in kernel.sessions.records.values()
    ):
        raise refused("another account has sessions on this place", place=given["id"])


def _require_new(kernel: "Kernel", who: Viewer, arguments: ApiModel) -> None:
    """Refuse to make a note with the id of another's, which would answer with that one."""
    id = arguments.model_dump().get("id")
    if id in kernel.notes.notes and not kernel.sessions.owners.sees(who, id, "note"):
        raise refused(f"there is a note {id} already", id=id, taken="note")


async def answer(
    kernel: "Kernel", method: str, arguments: ApiModel, run: Callable[[], Awaitable[Any]]
) -> Any:
    """Answer a method as far as whoever asks may."""
    who = viewer()
    if who is None or not method.startswith("kernel."):
        return await run()
    owners = kernel.sessions.owners
    _require_own(owners, who, method, arguments)
    if method in NEW_ID:
        _require_new(kernel, who, arguments)
    if method == "kernel.places.delete":
        _require_own_place(kernel, who, arguments)
    result = await run()
    if method in LISTS:
        field, kinds, name = LISTS[method]
        mine = [each for each in result[field] if owners.sees(who, each[name], *kinds)]
        return {**result, field: mine}
    if method in ARRANGED:
        return ARRANGED[method](owners, who, result)
    return result


async def identify(
    kernel: "Kernel", account: Account | None, headers: Mapping[str, str]
) -> Viewer | None:
    """Who a request comes from: the account signed in, else the owner of the session
    whose key it gives, else nobody in particular."""
    if account is not None:
        return await kernel.sessions.owners.signed_in(account.email, account.first)
    if key := headers.get(SESSION_KEY):
        with suppress(RpcError):
            record = await kernel.messages.sender(key)
            return kernel.sessions.owners.owner(record.id, "session")
    return None


def install(kernel: "Kernel") -> None:
    """Keep each request and event to whom it is for."""
    kernel.table.around = partial(answer, kernel)
    owners = kernel.sessions.owners
    kernel.events.view = partial(event_view, owners)
    kernel.usage.counted = lambda id: owners.sees(viewer(), id, "session")
