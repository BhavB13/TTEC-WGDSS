"""The settings an administrator may change on screen, checked before they are kept.

They are stored in ``settings.json`` in the data folder. Passwords and keys can be
replaced but are never sent back to a browser.
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.core.config import DATA_DIR, Settings, settings
from app.core.files import write_whole

SECRETS = frozenset({"SCADA_API_TOKEN", "SCADA_API_PASSWORD", "OPEN_METEO_API_KEY"})
# A saved password goes only where it was meant to go.
_SCADA_DESTINATION = ("SCADA_API_URL", "SCADA_API_ALLOW_INSECURE_HTTP", "SCADA_API_CA_CERT_PATH")
_SCADA_SECRETS = ("SCADA_API_TOKEN", "SCADA_API_PASSWORD")
# Not on the page, but about the grid rather than about one server.
OPERATIONAL = frozenset({"TELEMETRY_RULES_JSON"})

Text = Field(max_length=500)
Name = Field(min_length=1, max_length=100)
Share = Field(gt=0, lt=1)


class SettingsProblem(ValueError):
    """Something in the settings is wrong. The message is for the administrator."""


class Editable(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    SCADA_API_ENABLED: bool
    SCADA_API_URL: str = Text
    SCADA_API_AUTH_MODE: str = Text
    SCADA_API_TOKEN: str = Field(max_length=5000)
    SCADA_API_KEY_HEADER: str = Name
    SCADA_API_USERNAME: str = Text
    SCADA_API_PASSWORD: str = Text
    SCADA_API_CA_CERT_PATH: str = Text
    SCADA_API_ALLOW_INSECURE_HTTP: bool
    SCADA_API_TIMEZONE: str = Name
    SCADA_API_POLL_SECONDS: int = Field(ge=5, le=3600)
    SCADA_API_TAG_MAP_JSON: str = Field(max_length=2000)
    SCADA_API_PARAM_TAGS: str = Name
    SCADA_API_PARAM_START: str = Name
    SCADA_API_PARAM_END: str = Name
    SCADA_API_PARAM_CURSOR: str = Name
    SCADA_API_RECORDS_PATH: str = Text
    SCADA_API_NEXT_CURSOR_PATH: str = Text
    SCADA_API_FIELD_TAG: str = Name
    SCADA_API_FIELD_TIME: str = Name
    SCADA_API_FIELD_VALUE: str = Name
    SCADA_API_FIELD_QUALITY: str = Text
    SCADA_API_FIELD_UNIT: str = Text
    SCADA_API_GOOD_QUALITY: str = Text
    SCADA_API_BAD_QUALITY: str = Text

    OPEN_METEO_API_KEY: str = Text
    FORECAST_EXTRA_HOLIDAY_DATES: str = Text

    OPERATING_POLICY_STATUS: str = Field(pattern="^(CONFIRMED|PROTOTYPE_UNCONFIRMED)$")
    CAPACITY_RISK_REQUIRED_RESERVE_MW: float = Field(ge=0, le=1000)
    CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD: float = Share
    CAPACITY_RISK_PREPARE_PROBABILITY_THRESHOLD: float = Share
    CAPACITY_RISK_ADD_GENERATION_PROBABILITY_THRESHOLD: float = Share
    CAPACITY_PLAN_SMALL_BLOCK_LABEL: str = Name
    CAPACITY_PLAN_SMALL_BLOCK_CAPACITY_MW: float = Field(gt=0, le=1000)
    CAPACITY_PLAN_SMALL_STARTABLE_COUNT: int = Field(ge=0, le=50)
    CAPACITY_PLAN_SMALL_STARTUP_LEAD_MINUTES: int = Field(ge=1, le=1440)
    CAPACITY_PLAN_SMALL_VERIFICATION_STATUS: str = Field(pattern="^(CONFIRMED|UNCONFIRMED)$")
    CAPACITY_PLAN_HEAVY_BLOCKS_MW: str = Text
    CAPACITY_PLAN_HEAVY_STARTUP_LEAD_MINUTES: int = Field(ge=1, le=1440)
    CAPACITY_PLAN_HEAVY_VERIFICATION_STATUS: str = Field(
        pattern="^(CONFIRMED|UNCONFIRMED|UNCONFIGURED)$"
    )

    BACKUP_DIR: str = Text

    @field_validator("FORECAST_EXTRA_HOLIDAY_DATES")
    @classmethod
    def _dates(cls, text: str) -> str:
        for item in filter(None, (part.strip() for part in text.split(","))):
            try:
                date.fromisoformat(item)
            except ValueError:
                raise ValueError(f"{item} is not a date like 2026-12-25") from None
        return text

    @field_validator("CAPACITY_PLAN_HEAVY_BLOCKS_MW")
    @classmethod
    def _sizes(cls, text: str) -> str:
        for item in filter(None, (part.strip() for part in text.split(","))):
            try:
                good = 0 < float(item) <= 1000
            except ValueError:
                good = False
            if not good:
                raise ValueError(f"{item} is not a size in MW, such as 60")
        return text


NAMES = tuple(Editable.model_fields)


def fixed_elsewhere() -> list[str]:
    """Settings taken from the computer's environment, which the page cannot change."""

    return [name for name in NAMES if name in os.environ]


def shown() -> dict[str, object]:
    return {name: getattr(settings, name) for name in NAMES if name not in SECRETS}


def candidate(changes: dict[str, object]) -> Settings:
    """The settings as they would be, or SettingsProblem."""

    from app.telemetry.client import ScadaApiClient, ScadaApiError
    from app.telemetry.fields import tag_map

    blocked = [name for name in changes if name in fixed_elsewhere()]
    if blocked:
        raise SettingsProblem(f"{blocked[0]} is set on the server computer and stays as it is")
    moved = any(
        name in changes and _place(name, changes[name]) != _place(name, getattr(settings, name))
        for name in _SCADA_DESTINATION
    )
    for name in _SCADA_SECRETS:
        if moved and getattr(settings, name) and name not in changes:
            raise SettingsProblem("Enter the SCADA password or token again for the new address")
    try:
        wanted = Editable(**{name: getattr(settings, name) for name in NAMES} | changes)
    except ValidationError as exc:
        first = exc.errors()[0]
        name = first["loc"][0] if first["loc"] else "Settings"
        raise SettingsProblem(
            f"{name}: {first['msg'].removeprefix('Value error, ')}"
        ) from None
    if not (
        wanted.CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD
        < wanted.CAPACITY_RISK_PREPARE_PROBABILITY_THRESHOLD
        < wanted.CAPACITY_RISK_ADD_GENERATION_PROBABILITY_THRESHOLD
    ):
        raise SettingsProblem("The Watch, Prepare and Act levels must rise in that order")
    if wanted.BACKUP_DIR and not Path(wanted.BACKUP_DIR).is_absolute():
        raise SettingsProblem("Give the full path of the backup folder")
    values = {
        name: getattr(wanted, name)
        for name in NAMES
        if name in changes or name not in SECRETS
    }
    result = settings.model_copy(update=values)
    try:
        tag_map(result)
        if result.SCADA_API_ENABLED:
            ScadaApiClient(result)
    except (ScadaApiError, ValueError, KeyError) as exc:
        raise SettingsProblem(str(exc)) from None
    return result


def _place(name: str, value: object) -> object:
    if name != "SCADA_API_URL":
        return value
    parts = urlsplit(str(value).strip())
    return parts.scheme.lower(), parts.netloc.lower()


def restored(saved: dict[str, object]) -> tuple[dict[str, object], bool]:
    """Settings from a backup, joined with what belongs to this server.

    Passwords, ports and certificates stay as they are here. The second value says
    whether the SCADA password was left out because the backup reads from another
    place. Collecting then waits until an administrator turns it on.
    """

    def effective(values: dict[str, object], name: str) -> object:
        # The computer's environment wins over the file, as in config.py.
        return os.environ.get(name, values.get(name, Settings.model_fields[name].default))

    def places(values: dict[str, object]) -> list[object]:
        return [_place(name, effective(values, name)) for name in _SCADA_DESTINATION]

    here = read_saved()
    joined = {name: v for name, v in here.items() if name not in NAMES or name in SECRETS}
    joined |= {
        name: v
        for name, v in saved.items()
        if name in OPERATIONAL or (name in NAMES and name not in SECRETS)
    }
    secret = any(effective(here, name) for name in _SCADA_SECRETS)
    forgotten = secret and places(saved) != places(here)
    if forgotten:
        if "SCADA_API_ENABLED" in os.environ:
            raise SettingsProblem(
                "This backup reads SCADA from another address, and collecting is turned on "
                "by the server's environment. Remove SCADA_API_ENABLED there first"
            )
        for name in _SCADA_SECRETS:
            joined.pop(name, None)
        joined["SCADA_API_ENABLED"] = False
    return joined, forgotten


def keep(changes: dict[str, object]) -> list[str]:
    """Store checked changes. Returns the names that really changed."""

    wanted = candidate(changes)
    if DATA_DIR is None:
        raise SettingsProblem(
            "This copy of WGDSS runs from its source. Change backend/.env and start it again"
        )
    changed = [name for name in changes if getattr(wanted, name) != getattr(settings, name)]
    if changed:
        saved = read_saved()
        saved.update({name: getattr(wanted, name) for name in changed})
        write_saved(saved)
    return changed


def read_saved() -> dict[str, object]:
    path = DATA_DIR / "settings.json"
    return json.loads(path.read_text("utf-8")) if path.exists() else {}


def write_saved(values: dict[str, object]) -> None:
    write_whole(DATA_DIR / "settings.json", json.dumps(values, indent=2).encode())
