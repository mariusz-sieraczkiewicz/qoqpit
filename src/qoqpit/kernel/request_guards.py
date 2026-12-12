"""Who may be answered: a plugin may refuse a request over HTTP or the WebSocket before
anything answers it, such as one of a person who has not signed in.

A `RequestGuard` contributed to `REQUEST_GUARDS` sees every request and WebSocket
handshake that passed the origin check. Without one the kernel answers them all.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable

from qoqpit.kernel.kinds import Kind


@dataclass(frozen=True)
class Visit:
    """A request as a guard sees it."""

    peer: str | None
    """The address the connection came from."""
    headers: Mapping[str, str]
    """The request's headers, their names in lower case."""


@dataclass(frozen=True)
class Refusal:
    status: Literal[401, 403]
    """401: who asks is not known; 403: they are known and not let in."""
    reason: str
    """Why, in words for the person."""


@runtime_checkable
class RequestGuard(Protocol):
    """`id` is unique among the guards. `refusal` is asked before each request and gives
    None to let it through; a guard that raises refuses it."""

    @property
    def id(self) -> str: ...

    async def refusal(self, visit: Visit) -> Refusal | None: ...


REQUEST_GUARDS: Kind[RequestGuard] = Kind("request-guards", RequestGuard, lambda guard: guard.id)
