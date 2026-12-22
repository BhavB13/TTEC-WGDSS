"""Read-only HTTP client for an approved SCADA API export.

T&TEC has not yet supplied its API contract, so nothing here claims to be an
AspenTech OSI interface. Address, credentials, parameter names and response
layout are all settings. The client can only send GET requests.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import requests

from app.core.config import Settings, settings
from app.telemetry.clock import to_utc_naive

MAX_RESPONSE_BYTES = 25 * 1024 * 1024
MAX_PAGES = 200
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class ScadaApiError(RuntimeError):
    """A failed read. Messages never contain credentials or response bodies."""


@dataclass(frozen=True)
class RawReading:
    tag: str
    observed_at: datetime  # naive UTC
    value: float | None
    raw_value: str
    raw_quality: str = ""
    unit: str = ""


@dataclass
class ReadingBatch:
    readings: list[RawReading] = field(default_factory=list)
    malformed: int = 0
    # True when the answer came from the WGDSS simulator.
    simulated: bool = False


SIMULATOR_HEADER = "X-WGDSS-Simulator"


class TelemetrySource(Protocol):
    def fetch(self, tags: list[str], start: datetime, end: datetime) -> ReadingBatch: ...


class ScadaApiClient:
    def __init__(self, config: Settings = settings, session: requests.Session | None = None) -> None:
        self.config = config
        self.url = config.SCADA_API_URL.strip()
        self._validate()
        self.session = session or requests.Session()
        # Ignore proxy and .netrc settings from the host, which could redirect
        # SCADA traffic or attach credentials the operator did not configure.
        self.session.trust_env = False
        self.naive_tz = ZoneInfo(config.SCADA_API_TIMEZONE)

    def _validate(self) -> None:
        parts = urlsplit(self.url)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise ScadaApiError("SCADA_API_URL must be a full http(s) address")
        if parts.username or parts.password:
            raise ScadaApiError("Put SCADA credentials in their own settings, not in the address")
        if (
            parts.scheme == "http"
            and parts.hostname not in LOOPBACK_HOSTS
            and not self.config.SCADA_API_ALLOW_INSECURE_HTTP
        ):
            raise ScadaApiError("SCADA_API_URL must use https")
        mode = self.config.SCADA_API_AUTH_MODE.strip().lower()
        required = {
            "none": (),
            "bearer": ("SCADA_API_TOKEN",),
            "api_key": ("SCADA_API_TOKEN", "SCADA_API_KEY_HEADER"),
            "basic": ("SCADA_API_USERNAME", "SCADA_API_PASSWORD"),
        }
        if mode not in required:
            raise ScadaApiError(f"Unsupported SCADA_API_AUTH_MODE: {mode!r}")
        missing = [name for name in required[mode] if not getattr(self.config, name).strip()]
        if missing:
            raise ScadaApiError("Missing SCADA API settings: " + ", ".join(missing))
        ca_path = self.config.SCADA_API_CA_CERT_PATH.strip()
        if ca_path and not Path(ca_path).is_file():
            raise ScadaApiError("SCADA_API_CA_CERT_PATH does not exist")

    def _auth(self) -> dict[str, Any]:
        mode = self.config.SCADA_API_AUTH_MODE.strip().lower()
        headers = {"Accept": "application/json", "User-Agent": "WGDSS-readonly/2"}
        if mode == "bearer":
            headers["Authorization"] = f"Bearer {self.config.SCADA_API_TOKEN}"
        elif mode == "api_key":
            headers[self.config.SCADA_API_KEY_HEADER] = self.config.SCADA_API_TOKEN
        basic = (
            (self.config.SCADA_API_USERNAME, self.config.SCADA_API_PASSWORD)
            if mode == "basic"
            else None
        )
        return {"headers": headers, "auth": basic}

    def fetch(self, tags: list[str], start: datetime, end: datetime) -> ReadingBatch:
        """Return readings observed in ``[start, end]`` (naive UTC)."""

        config = self.config
        params = {
            config.SCADA_API_PARAM_TAGS: ",".join(tags),
            config.SCADA_API_PARAM_START: _iso(start),
            config.SCADA_API_PARAM_END: _iso(end),
        }
        batch = ReadingBatch()
        seen_cursors: set[str] = set()
        for _ in range(MAX_PAGES):
            payload, simulated = self._get(params)
            batch.simulated = batch.simulated or simulated
            records = _path(payload, config.SCADA_API_RECORDS_PATH)
            if not isinstance(records, list):
                raise ScadaApiError("SCADA API response has no readings list where expected")
            for record in records:
                reading = self._parse(record)
                if reading is None:
                    batch.malformed += 1
                else:
                    batch.readings.append(reading)
            cursor_path = config.SCADA_API_NEXT_CURSOR_PATH.strip()
            cursor = _path(payload, cursor_path) if cursor_path else None
            if cursor in (None, ""):
                return batch
            if str(cursor) in seen_cursors:
                raise ScadaApiError("SCADA API repeated a page cursor")
            seen_cursors.add(str(cursor))
            params = {**params, config.SCADA_API_PARAM_CURSOR: str(cursor)}
        raise ScadaApiError("SCADA API returned too many pages")

    def _get(self, params: dict[str, str]) -> tuple[Any, bool]:
        try:
            with self.session.get(
                self.url,
                params=params,
                timeout=self.config.SCADA_API_TIMEOUT_SECONDS,
                verify=self.config.SCADA_API_CA_CERT_PATH.strip() or True,
                # A redirect could forward credentials to another host.
                allow_redirects=False,
                stream=True,
                **self._auth(),
            ) as response:
                if response.status_code != 200:
                    raise ScadaApiError(f"SCADA API answered HTTP {response.status_code}")
                simulated = SIMULATOR_HEADER in response.headers
                body = bytearray()
                for chunk in response.iter_content(65536):
                    body.extend(chunk)
                    if len(body) > MAX_RESPONSE_BYTES:
                        raise ScadaApiError("SCADA API response is too large")
        except requests.RequestException as exc:
            # str(exc) may contain the full request address.
            raise ScadaApiError(f"SCADA API unreachable ({type(exc).__name__})") from None
        try:
            return json.loads(body), simulated
        except ValueError:
            raise ScadaApiError("SCADA API did not return valid JSON") from None

    def _parse(self, record: Any) -> RawReading | None:
        config = self.config
        if not isinstance(record, dict):
            return None
        tag = _path(record, config.SCADA_API_FIELD_TAG)
        observed_at = _timestamp(_path(record, config.SCADA_API_FIELD_TIME), self.naive_tz)
        if not isinstance(tag, str) or not tag.strip() or observed_at is None:
            return None
        raw_value = _path(record, config.SCADA_API_FIELD_VALUE)
        quality = _path(record, config.SCADA_API_FIELD_QUALITY)
        unit = _path(record, config.SCADA_API_FIELD_UNIT)
        return RawReading(
            tag=tag.strip(),
            observed_at=observed_at,
            value=_number(raw_value),
            raw_value="" if raw_value is None else str(raw_value)[:64],
            raw_quality="" if quality is None else str(quality).strip()[:64],
            unit="" if unit is None else str(unit).strip()[:32],
        )


def _iso(value: datetime) -> str:
    return value.replace(microsecond=0).isoformat() + "Z"


def _path(payload: Any, path: str) -> Any:
    """Follow a dotted path such as ``data.items``; an empty path is the payload."""

    for part in filter(None, path.strip().split(".")):
        if not isinstance(payload, dict):
            return None
        payload = payload.get(part)
    return payload


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _timestamp(value: Any, naive_tz: ZoneInfo) -> datetime | None:
    try:
        if isinstance(value, bool) or value is None:
            return None
        if isinstance(value, (int, float)):
            seconds = value / 1000 if abs(value) > 1e11 else value
            return datetime.fromtimestamp(seconds, timezone.utc).replace(tzinfo=None)
        return to_utc_naive(datetime.fromisoformat(str(value).strip()), naive_tz)
    except (ValueError, OverflowError, OSError):
        return None
