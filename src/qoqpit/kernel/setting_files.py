"""The settings' values as kept: in `settings.json` and `secrets.json` of the data
directory, and in memory as `Stored`."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from qoqpit.kernel.data import KeptFiles, keep_unreadable, read_json

if TYPE_CHECKING:
    from qoqpit.kernel.settings import Setting

SETTINGS_FILE = "settings.json"
SECRETS_FILE = "secrets.json"
"""Both in the data directory; written whole, atomically, readable by the owner only."""


@dataclass
class Stored:
    shared: dict[str, Any] = field(default_factory=dict)
    devices: dict[str, dict[str, Any]] = field(default_factory=dict)
    secrets: dict[str, str] = field(default_factory=dict)
    accounts: dict[str, dict[str, Any]] = field(default_factory=dict)
    """The values of personal settings of the accounts other than the first."""

    def find(self, setting: "Setting[Any]", device: str | None, account: str | None = None) -> Any:
        if setting.secret:
            return self.secrets.get(setting.key)
        if setting.scope == "device":
            return None if device is None else self.devices.get(device, {}).get(setting.key)
        values = self.shared if account is None else self.accounts.get(account, {})
        return values.get(setting.key)

    def changed(
        self, setting: "Setting[Any]", value: Any, device: str | None, account: str | None = None
    ) -> "Stored":
        """A copy with the setting's value, or without it when `value` is None."""
        stored = Stored(
            dict(self.shared), dict(self.devices), dict(self.secrets), dict(self.accounts)
        )
        values: dict[str, Any] = stored.shared
        if setting.secret:
            values = stored.secrets
        elif device is not None:
            values = stored.devices[device] = dict(self.devices.get(device, {}))
        elif account is not None:
            values = stored.accounts[account] = dict(self.accounts.get(account, {}))
        if value is None:
            values.pop(setting.key, None)
        else:
            values[setting.key] = value
        if device is not None and not values:
            del stored.devices[device]
        return stored


def load(data: Path) -> Stored:
    settings, secrets = read_json(data / SETTINGS_FILE), read_json(data / SECRETS_FILE)
    shared, devices = settings.get("shared", {}), settings.get("devices", {})
    shared = shared if isinstance(shared, dict) else {}
    devices = (
        {name: values for name, values in devices.items() if isinstance(values, dict)}
        if isinstance(devices, dict)
        else {}
    )
    secrets = {key: value for key, value in secrets.items() if isinstance(value, str)}
    accounts = settings.get("accounts", {})
    accounts = (
        {name: values for name, values in accounts.items() if isinstance(values, dict)}
        if isinstance(accounts, dict)
        else {}
    )
    return Stored(shared, devices, secrets, accounts)


def save_settings(data: Path, stored: Stored, files: KeptFiles) -> None:
    path = data / SETTINGS_FILE
    content = read_json(path)
    devices = content.get("devices", {})
    unreadable = (
        {name: value for name, value in devices.items() if not isinstance(value, dict)}
        if isinstance(devices, dict)
        else {}
    )
    if (
        not isinstance(devices, dict)
        or not isinstance(content.get("shared", {}), dict)
        or not unreadable.keys().isdisjoint(stored.devices)
    ):
        keep_unreadable(path, move=False)
    updated = {"shared": stored.shared, "devices": {**unreadable, **stored.devices}}
    if stored.accounts:
        updated["accounts"] = stored.accounts
    files.json(path, {**content, **updated})


def save_secrets(data: Path, stored: Stored, files: KeptFiles) -> None:
    path = data / SECRETS_FILE
    unreadable = {
        key: value for key, value in read_json(path).items() if not isinstance(value, str)
    }
    if not unreadable.keys().isdisjoint(stored.secrets):
        keep_unreadable(path, move=False)
    files.json(path, {**unreadable, **stored.secrets})
