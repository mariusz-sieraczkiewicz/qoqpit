"""Every request guard runs the same contract suite: the fake, and the accounts'."""

from qoqpit.kernel.request_guards import RequestGuard, Visit
from qoqpit.plugins.accounts.guard import AccessGuard, SignIn
from qoqpit.testing.request_guards import LET_IN, FakeRequestGuard, RequestGuardContract


class TestFakeRequestGuard(RequestGuardContract):
    def guard(self) -> RequestGuard:
        return FakeRequestGuard()

    def admitted(self) -> Visit:
        return Visit("203.0.113.7", {LET_IN: "yes"})


class TestAccessGuard(RequestGuardContract):
    def guard(self) -> RequestGuard:
        sign_in = SignIn("family.cloudflareaccess.com", "tag", frozenset({"anna@example.com"}))
        return AccessGuard(lambda: sign_in)

    def admitted(self) -> Visit:
        return Visit("127.0.0.1", {"host": "127.0.0.1:7800", "user-agent": "Python-urllib/3.13"})
