"""Accounts: who may use Qoqpit, each known by the e-mail of their Cloudflare Access
sign-in. Qoqpit keeps no passwords of its own."""

import json
import re

from qoqpit.plugin_api import (
    PROBLEMS,
    REQUEST_GUARDS,
    ItemField,
    Plugin,
    Problem,
    Setting,
    SettingList,
)

from .guard import AccessGuard, SignIn

TEAM_DOMAIN = re.compile(r"[a-z0-9-]+\.cloudflareaccess\.com")

TEAM = Setting(
    name="team",
    value_type=str,
    default="",
    label="Cloudflare team domain",
    description="Where your Cloudflare Access sign-in is, such as myteam.cloudflareaccess.com.",
)
AUDIENCE = Setting(
    name="audience",
    value_type=str,
    default="",
    label="Application audience (AUD) tag",
    description="The AUD tag of this application in Cloudflare Access.",
)
ACCOUNTS = Setting(
    name="accounts",
    value_type=str,
    default="[]",
    label="Accounts",
    description="Who may use Qoqpit, by the e-mail they sign in with. Once the team, the tag "
    "and an account are filled in, every browser must be signed in as one of these.",
    items=SettingList(
        item="account",
        fields=(
            ItemField(name="email", label="E-mail", example="anna@example.com"),
            ItemField(name="name", label="Name", optional=True, example="Anna"),
        ),
    ),
)


def emails(accounts: str) -> tuple[str, ...]:
    """The e-mails of the accounts kept in the setting, as listed; none from one that cannot
    be read."""
    try:
        return tuple(str(account["email"]).strip().lower() for account in json.loads(accounts))
    except (ValueError, KeyError, TypeError):
        return ()


class NotSetUp:
    """The warning while the plugin is on and lets everyone in."""

    id = "accounts"

    def __init__(self, guard: AccessGuard) -> None:
        self.guard = guard

    async def problems(self) -> list[Problem]:
        if self.guard.sign_in() is not None:
            return []
        return [
            Problem(
                source="plugin",
                id="accounts",
                title="Sign-in is not required yet",
                reason="Fill in the Cloudflare team domain, the AUD tag and an account.",
                page="accounts",
            )
        ]


def setup(plugin: Plugin) -> None:
    team, audience, accounts = (plugin.setting(one) for one in (TEAM, AUDIENCE, ACCOUNTS))

    def sign_in() -> SignIn | None:
        domain = plugin.value(team).strip().removeprefix("https://").rstrip("/").lower()
        tag, listed = plugin.value(audience).strip(), plugin.value(accounts).strip()
        if not TEAM_DOMAIN.fullmatch(domain) or not tag or listed in ("", "[]"):
            return None
        return SignIn(domain, tag, emails(listed))

    guard = AccessGuard(sign_in)
    plugin.contribute(REQUEST_GUARDS, guard)
    plugin.contribute(PROBLEMS, NotSetUp(guard))
