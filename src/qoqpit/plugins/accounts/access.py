"""The credential Cloudflare Access adds to each request it lets through: a JSON Web Token
signed with RS256 by a key the team publishes.
https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/validating-json/
"""

import asyncio
import json
import time
import urllib.request
from base64 import urlsafe_b64decode
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.hashes import SHA256

LEEWAY = 30
"""Seconds the clocks of Cloudflare and this computer may differ."""
AGAIN_AFTER = 60
"""Seconds before the team's keys are asked for again for a key not among them."""
RETRY_AFTER = 5
"""Seconds before they are asked for again while none could be read."""
TIMEOUT = 10

Keys = dict[str, rsa.RSAPublicKey]


class NotSignedInError(Exception):
    """Why a credential does not say who asks, in words for the person."""


def decoded(part: str) -> bytes:
    return urlsafe_b64decode(part + "=" * (-len(part) % 4))


def fetch_keys(team: str) -> Keys:
    """The keys `team` signs with now, by their id."""
    request = urllib.request.Request(
        f"https://{team}/cdn-cgi/access/certs", headers={"User-Agent": "Qoqpit"}
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as reply:  # noqa: S310 - the same
        published = json.load(reply)
    return {
        key["kid"]: rsa.RSAPublicNumbers(
            int.from_bytes(decoded(key["e"])), int.from_bytes(decoded(key["n"]))
        ).public_key()
        for key in published["keys"]
        if key.get("kty") == "RSA"
    }


class TeamKeys:
    """A team's keys, read when first needed and again when a credential names another."""

    def __init__(self) -> None:
        self.team, self.keys, self.asked = "", Keys(), 0.0
        self.lock = asyncio.Lock()

    async def get(self, team: str, id: str) -> rsa.RSAPublicKey:
        async with self.lock:
            if team != self.team:
                self.team, self.keys, self.asked = team, {}, 0.0
            wait = AGAIN_AFTER if self.keys else RETRY_AFTER
            if id not in self.keys and time.monotonic() - self.asked >= wait:
                self.asked = time.monotonic()
                try:
                    self.keys = await asyncio.to_thread(fetch_keys, team)
                except (OSError, ValueError, KeyError, TypeError) as error:
                    raise NotSignedInError(f"The keys of {team} cannot be read: {error}") from None
            if id not in self.keys:
                raise NotSignedInError(
                    "The sign-in is signed with a key the team does not publish."
                )
            return self.keys[id]


def _current(claims: dict[str, Any], team: str, audience: str) -> bool:
    now = time.time()
    meant = claims.get("aud")
    return (
        claims.get("iss") == f"https://{team}"
        and audience in (meant if isinstance(meant, list) else [meant])
        and float(claims["exp"]) > now - LEEWAY
        and float(claims.get("nbf", 0)) <= now + LEEWAY
    )


async def signed_in_email(token: str, keys: TeamKeys, team: str, audience: str) -> str:
    """The e-mail of the person `token` was signed for, once it is shown to be the team's,
    meant for this application and current."""
    try:
        head, body, signature = token.split(".")
        header = json.loads(decoded(head))
        if header["alg"] != "RS256":
            raise NotSignedInError("The sign-in is not signed with RS256.")
        key = await keys.get(team, str(header["kid"]))
        key.verify(decoded(signature), f"{head}.{body}".encode(), padding.PKCS1v15(), SHA256())
        claims = json.loads(decoded(body))
        if not _current(claims, team, audience):
            raise NotSignedInError("The sign-in has expired or is for another application.")
        email = claims.get("email")
    except (InvalidSignature, ValueError, KeyError, TypeError, AttributeError):
        raise NotSignedInError("The sign-in is not valid.") from None
    if not isinstance(email, str) or not email:
        raise NotSignedInError("The sign-in names no e-mail.")
    return email
