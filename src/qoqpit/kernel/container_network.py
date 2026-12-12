"""A session container's network: its own, and closed to the computer it runs on.

Podman passes a container's connection to the computer on from the computer's loopback, so
it looks like one of the computer's own programs: Qoqpit's API would let it in. Each address
under which a container finds the computer therefore gets a route that leads nowhere, which
the container, without capabilities, cannot change."""

import hashlib
import ipaddress
import json
import re
import subprocess
import sys
from collections.abc import Sequence

import anyio

from qoqpit.kernel.places import PlaceError
from qoqpit.kernel.podman_runtime import COMMAND_TIME, local_only, podman_call
from qoqpit.kernel.processes import run_process

PODMAN_ADDRESSES = (
    "192.168.127.0/24",  # a `podman machine`'s network: the computer and Podman's port forwarder
    "169.254.0.0/16",  # the computer on Linux, as pasta gives it, and a cloud's metadata service
)
SUBNETS = range(128, 256)  # the upper half of 10.89.x.0/24, which Podman gives networks from
INET = re.compile(rb"\binet (\d+(?:\.\d+){3})\b")
UNLISTED = "Qoqpit could not list this computer's addresses, to close the container off from them."


async def computer_addresses() -> list[str]:
    """Every IPv4 address of this computer's interfaces, but its loopback's, which in a
    container is the container's own."""
    command = (
        ("/sbin/ifconfig", "-a") if sys.platform == "darwin" else ("ip", "-4", "-o", "addr", "show")
    )
    try:
        with anyio.fail_after(COMMAND_TIME):
            listed = await run_process(command, stdin=subprocess.DEVNULL)
    except (OSError, TimeoutError) as error:
        raise PlaceError(UNLISTED) from error
    if listed.returncode != 0:
        raise PlaceError(UNLISTED)
    found = (ipaddress.IPv4Address(each.decode()) for each in INET.findall(listed.stdout))
    return sorted({str(each) for each in found if not (each.is_loopback or each.is_unspecified)})


async def closed_destinations() -> list[str]:
    return [*PODMAN_ADDRESSES, *(f"{address}/32" for address in await computer_addresses())]


async def create_network(name: str, labels: Sequence[str]) -> None:
    """Create the session's own network. Its subnet is chosen here, so that the closed routes
    can lead to an address in it that nothing has."""
    closed = await closed_destinations()
    first = hashlib.sha256(name.encode()).digest()[0]
    for step in range(len(SUBNETS)):
        third = SUBNETS[(first + step) % len(SUBNETS)]
        made = await podman_call(
            "network",
            "create",
            "--driver=bridge",
            "--opt=isolate=true",
            f"--subnet=10.89.{third}.0/24",
            *(f"--route={destination},10.89.{third}.254" for destination in closed),
            *labels,
            "--",
            name,
        )
        if made.returncode == 0:
            return
        if b"already used" not in made.stderr:
            break
    raise PlaceError("Podman could not create the session's isolated network.")


async def close_network(
    name: str, network: str | None, container: str, labels: Sequence[str]
) -> None:
    """Move a container that can still reach this computer, such as one made before networks
    were closed or before the computer got an address, to a closed network. `network` is the
    ID of its network, None when an earlier move left it without one."""
    if network is not None:
        if set(await closed_destinations()) <= await routed(name):
            return
        await changed("network", "disconnect", "--force", "--", network, container)
        await changed("network", "rm", *local_only("--ignore"), "--", network)
    await create_network(name, labels)
    await changed("network", "connect", "--", name, container)


async def routed(name: str) -> set[str]:
    """The destinations the network has routes for."""
    inspected = await podman_call("network", "inspect", "--", name)
    if inspected.returncode != 0:
        raise PlaceError("Podman could not inspect the session's network.")
    try:
        routes = json.loads(inspected.stdout)[0].get("routes") or []
        return {str(route["destination"]) for route in routes}
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
        raise PlaceError("Podman returned an invalid session network.") from error


async def changed(*args: str) -> None:
    if (await podman_call(*args)).returncode != 0:
        raise PlaceError("Podman could not close the session's network off from this computer.")
