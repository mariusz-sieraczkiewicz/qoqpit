"""The contract every request guard keeps, and a guard that keeps it, for tests."""

from dataclasses import dataclass

import pytest

from qoqpit.kernel.request_guards import Account, Refusal, RequestGuard, Visit

LET_IN = "x-test-let-in"


@dataclass
class FakeRequestGuard:
    """Lets in the requests that carry the test's header."""

    id: str = "fake"

    async def admit(self, visit: Visit) -> Refusal | Account | None:
        return None if LET_IN in visit.headers else Refusal(401, "No pass.")


class RequestGuardContract:
    """A subclass gives its guard, a request it lets in and one it refuses."""

    def guard(self) -> RequestGuard:
        raise NotImplementedError

    def admitted(self) -> Visit:
        raise NotImplementedError

    def stranger(self) -> Visit:
        return Visit("203.0.113.7", {"host": "example.com", "user-agent": "Mozilla/5.0"})

    @pytest.mark.anyio
    async def test_lets_in_and_refuses(self) -> None:
        guard = self.guard()
        assert isinstance(guard, RequestGuard)
        assert guard.id
        assert not isinstance(await guard.admit(self.admitted()), Refusal)
        refusal = await guard.admit(self.stranger())
        assert isinstance(refusal, Refusal)
        assert refusal.status in (401, 403)
        assert refusal.reason
