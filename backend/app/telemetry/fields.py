"""The five SCADA quantities WGDSS uses, and the limits used to clean them.

The limits are engineering defaults, not confirmed T&TEC policy. Override any of
them with ``TELEMETRY_RULES_JSON``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace

from app.core.config import Settings, settings

DEMAND = "current_demand_mw"
TEMPERATURE = "temperature_c"
SPIN = "spinning_reserve_mw"
AVAILABLE = "available_capacity_mw"
ONLINE = "online_capacity_mw"

FIELDS = (DEMAND, TEMPERATURE, SPIN, AVAILABLE, ONLINE)
# Temperature has a weather-service substitute, so losing it does not take the
# grid picture out of the live state.
REQUIRED_LIVE_FIELDS = (DEMAND, SPIN, AVAILABLE, ONLINE)


# Tag names as they appear in the 2025-2026 trend exports.
DEFAULT_TAGS = {
    DEMAND: "PTL132 GENERATION TOTALS",
    TEMPERATURE: "MHO132 AVERAGE AMBIENT TEMPERATURE",
    SPIN: "GSYS SYSTEM_CORRECTED_SPIN_TOTAL",
    AVAILABLE: "GSYS SYSTEM_AVAIL_TOTAL",
    ONLINE: "GSYS SYSTEM_ONLN_TOTAL",
}


@dataclass(frozen=True)
class CleaningRule:
    minimum: float
    maximum: float
    # A step is suspicious above ``max_step + max_rate_per_minute * minutes``.
    max_step: float
    max_rate_per_minute: float
    # Identical readings for this long mean a frozen sensor. ``None`` disables
    # the check for quantities that legitimately hold still.
    stuck_minutes: int | None
    unit: str


# Demand may legitimately fall to zero in a blackout, so zero is in range. A
# single zero between normal readings is still removed as an isolated spike.
DEFAULT_RULES: dict[str, CleaningRule] = {
    DEMAND: CleaningRule(0.0, 2500.0, 40.0, 8.0, 30, "MW"),
    TEMPERATURE: CleaningRule(10.0, 45.0, 3.0, 0.5, 240, "C"),
    SPIN: CleaningRule(0.0, 1500.0, 80.0, 20.0, 120, "MW"),
    AVAILABLE: CleaningRule(0.0, 4000.0, 300.0, 50.0, None, "MW"),
    ONLINE: CleaningRule(0.0, 4000.0, 300.0, 50.0, None, "MW"),
}


def cleaning_rules() -> dict[str, CleaningRule]:
    text = settings.TELEMETRY_RULES_JSON.strip()
    if not text:
        return dict(DEFAULT_RULES)
    overrides = json.loads(text)
    unknown = set(overrides) - set(FIELDS)
    if unknown:
        raise ValueError(f"Unknown telemetry fields in TELEMETRY_RULES_JSON: {sorted(unknown)}")
    return {
        name: replace(rule, **overrides.get(name, {}))
        for name, rule in DEFAULT_RULES.items()
    }


def tag_map(config: Settings = settings) -> dict[str, str]:
    """Return ``{field: SCADA tag}``; defaults to the tags in the 2026 exports."""

    tags = dict(DEFAULT_TAGS)
    text = config.SCADA_API_TAG_MAP_JSON.strip()
    if text:
        overrides = json.loads(text)
        if not isinstance(overrides, dict):
            raise ValueError("SCADA_API_TAG_MAP_JSON must pair field names with tags")
        unknown = set(overrides) - set(FIELDS)
        if unknown:
            raise ValueError(f"Unknown telemetry fields in SCADA_API_TAG_MAP_JSON: {sorted(unknown)}")
        tags.update({name: str(tag).strip() for name, tag in overrides.items()})
    if len(set(tags.values())) != len(tags) or not all(tags.values()):
        raise ValueError("Every telemetry field needs its own non-empty SCADA tag")
    return tags
