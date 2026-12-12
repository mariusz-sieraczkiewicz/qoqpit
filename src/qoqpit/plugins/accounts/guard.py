"""Which requests are let in: a signed-in person's who has an account, and those of this
computer's own programs, such as the commands of the agents' sessions."""

from collections.abc import Callable
from dataclasses import dataclass
from ipaddress import ip_address

from qoqpit.plugin_api import Account, Refusal, Visit

from .access import NotSignedInError, TeamKeys, signed_in_email

CREDENTIAL = "cf-access-jwt-assertion"
OWN_NAMES = ("127.0.0.1", "localhost", "[::1]")
FORWARDED = ("cf-connecting-ip", "cf-ray", "x-forwarded-for")
"""Headers of a request passed on from elsewhere, which Cloudflare's tunnel adds."""


@dataclass(frozen=True)
class SignIn:
    """What is needed to know who asks."""

    team: str
    audience: str
    accounts: tuple[str, ...]
    """The accounts' e-mails, in lower case, as listed: the first is the first account."""


def local_program(visit: Visit) -> bool:
    """A request of a program on this computer: from it, to it by its own name, neither
    passed on by a proxy nor made by a browser."""
    headers = visit.headers
    host = headers.get("host", "")
    name = host if host.endswith("]") else host.rsplit(":", 1)[0]
    browser = (
        "origin" in headers
        or "sec-fetch-site" in headers
        or headers.get("user-agent", "").startswith("Mozilla/")
    )
    try:
        own = visit.peer is not None and ip_address(visit.peer).is_loopback
    except ValueError:
        own = False
    return own and name in OWN_NAMES and not browser and not any(h in headers for h in FORWARDED)


class AccessGuard:
    """Lets everyone in while `sign_in` gives None, as it does until it is set up."""

    id = "accounts"

    def __init__(self, sign_in: Callable[[], SignIn | None]) -> None:
        self.sign_in, self.keys = sign_in, TeamKeys()

    async def admit(self, visit: Visit) -> Refusal | Account | None:
        sign_in = self.sign_in()
        if sign_in is None or local_program(visit):
            return None
        token = visit.headers.get(CREDENTIAL)
        if token is None:
            return Refusal(401, "Sign in through Cloudflare Access to use Qoqpit.")
        try:
            email = await signed_in_email(token, self.keys, sign_in.team, sign_in.audience)
        except NotSignedInError as error:
            return Refusal(401, str(error))
        if email.lower() not in sign_in.accounts:
            return Refusal(403, f"{email} has no account here.")
        return Account(email.lower(), sign_in.accounts[0])
