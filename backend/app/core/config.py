import os
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import (
    BaseSettings,
    InitSettingsSource,
    JsonConfigSettingsSource,
    SettingsConfigDict,
)

# Set by the installed program. It holds the database, settings, models, logs and
# backups. Without it WGDSS runs from its source, with backend/.env.
DATA_DIR = Path(os.environ["WGDSS_DATA_DIR"]) if os.environ.get("WGDSS_DATA_DIR") else None


class Settings(BaseSettings):
    APP_NAME: str = "T&TEC Weather-Based Generation Decision Support System"
    API_V1_PREFIX: str = "/api/v1"
    # No DEBUG setting exists. Starlette's debug path returns tracebacks to the
    # client and bypasses the unhandled-exception handler that applies security
    # headers. Use LOG_LEVEL for diagnostic verbosity instead.
    LOG_LEVEL: str = "INFO"
    LOG_JSON: bool = True
    CORS_ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATABASE_URL: str = "sqlite:///./wgdss.db"
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE_SECONDS: int = 1800

    OPEN_METEO_BASE_URL: str = "https://api.open-meteo.com/v1/forecast"
    OPEN_METEO_PREVIOUS_RUNS_URL: str = (
        "https://previous-runs-api.open-meteo.com/v1/forecast"
    )
    # For a paid plan. The standard addresses then change to the customer ones.
    OPEN_METEO_API_KEY: str = ""
    # Sent when fetching map pictures. OpenStreetMap asks each site for its own.
    MAP_USER_AGENT: str = "operations-map/2.0"
    MET_NORWAY_BASE_URL: str = (
        "https://api.met.no/weatherapi/locationforecast/2.0/compact"
    )
    MET_NORWAY_USER_AGENT: str = "TTEC-WGDSS/1.0 (+https://www.ttec.co.tt/)"
    WEATHER_API_BASE_URL: str = "https://api.weatherapi.com/v1"
    WEATHER_API_KEY: str = ""
    ENABLE_WEATHERAPI_FALLBACK: bool = False
    NHC_CURRENT_STORMS_URL: str = "https://www.nhc.noaa.gov/CurrentStorms.json"
    NHC_STORM_TRACKING_TIMEOUT_SECONDS: float = 10.0
    NHC_STORM_TRACKING_CACHE_TTL_SECONDS: int = 900
    NHC_USER_AGENT: str = "TTEC-WGDSS/1.0 (+https://www.ttec.co.tt/)"

    # Piarco is a low-elevation, operationally representative Trinidad location.
    DEFAULT_LATITUDE: float = 10.5953
    DEFAULT_LONGITUDE: float = -61.3372
    WEATHER_SITE_ALTITUDE_METERS: int = 12

    WEATHER_TIMEOUT_SECONDS: float = 10.0
    WEATHER_RETRY_ATTEMPTS: int = 3
    WEATHER_RETRY_BACKOFF_SECONDS: float = 0.75
    WEATHER_CACHE_TTL_SECONDS: int = 300
    WEATHER_CONSENSUS_TIMEOUT_SECONDS: float = 12.0
    OPEN_METEO_DAILY_REQUEST_LIMIT: int = 9000
    WEATHER_API_MONTHLY_REQUEST_LIMIT: int = 90000
    TEMPERATURE_AGGREGATION_ENABLED: bool = True
    TEMPERATURE_AGGREGATION_MIN_WEIGHT_COVERAGE_PERCENT: float = 70.0
    TEMPERATURE_AGGREGATION_POLICY_STATUS: str = "PROTOTYPE_UNCONFIRMED"
    DATABASE_AUTO_CREATE: bool = True
    FORECAST_EXTRA_HOLIDAY_DATES: str = ""

    # Live, read-only SCADA API export. Off until T&TEC supplies and approves the
    # address, credentials and response layout. Names below describe a neutral
    # JSON layout, not a real AspenTech OSI interface.
    SCADA_API_ENABLED: bool = False
    SCADA_API_URL: str = ""
    SCADA_API_AUTH_MODE: str = "none"  # none, bearer, api_key or basic
    SCADA_API_TOKEN: str = ""
    SCADA_API_KEY_HEADER: str = "X-API-Key"
    SCADA_API_USERNAME: str = ""
    SCADA_API_PASSWORD: str = ""
    SCADA_API_CA_CERT_PATH: str = ""
    SCADA_API_ALLOW_INSECURE_HTTP: bool = False
    SCADA_API_TIMEOUT_SECONDS: float = Field(15.0, gt=0)
    SCADA_API_TIMEZONE: str = "America/Port_of_Spain"
    SCADA_API_TAG_MAP_JSON: str = ""
    SCADA_API_PARAM_TAGS: str = "tags"
    SCADA_API_PARAM_START: str = "start"
    SCADA_API_PARAM_END: str = "end"
    SCADA_API_PARAM_CURSOR: str = "cursor"
    SCADA_API_RECORDS_PATH: str = "readings"
    SCADA_API_NEXT_CURSOR_PATH: str = "next_cursor"
    SCADA_API_FIELD_TAG: str = "tag"
    SCADA_API_FIELD_TIME: str = "timestamp"
    SCADA_API_FIELD_VALUE: str = "value"
    SCADA_API_FIELD_QUALITY: str = "quality"
    SCADA_API_FIELD_UNIT: str = "unit"
    SCADA_API_GOOD_QUALITY: str = "good"
    SCADA_API_BAD_QUALITY: str = "bad,invalid,failed"
    SCADA_API_POLL_SECONDS: int = Field(60, ge=1)
    SCADA_API_CHUNK_HOURS: int = Field(6, ge=1)
    SCADA_API_MAX_BACKFILL_HOURS: int = Field(168, ge=1)
    # Each poll re-reads this much, so slightly late readings are not missed.
    SCADA_API_OVERLAP_SECONDS: int = Field(300, ge=0)
    # Longer holes are asked for again at this interval.
    SCADA_API_RESCAN_MINUTES: int = Field(30, ge=1)
    TELEMETRY_RULES_JSON: str = ""
    FORECAST_MODEL_DIR: str = "var/forecast"
    FORECAST_RETRAIN_DAYS: int = Field(7, ge=1)
    # An hour needs this share of its minutes covered before it counts.
    SCADA_MIN_HOURLY_COVERAGE: float = 0.90
    # Readings further apart than this are never joined up.
    TELEMETRY_MAX_GAP_MINUTES: int = Field(10, ge=1)
    TELEMETRY_LIVE_MAX_AGE_SECONDS: int = Field(180, ge=1)
    TELEMETRY_DELAYED_MAX_AGE_SECONDS: int = Field(900, ge=1)

    # Operator-policy assumptions are configurable and remain explicitly
    # unconfirmed until T&TEC control engineering approves them.
    OPERATING_POLICY_STATUS: str = "PROTOTYPE_UNCONFIRMED"
    CAPACITY_RISK_REQUIRED_RESERVE_MW: float = 30.0
    CAPACITY_RISK_WATCH_PROBABILITY_THRESHOLD: float = 0.20
    CAPACITY_RISK_PREPARE_PROBABILITY_THRESHOLD: float = 0.50
    CAPACITY_RISK_ADD_GENERATION_PROBABILITY_THRESHOLD: float = 0.80

    # Aggregate capacity-planning roster. WGDSS models these as advisory
    # capacity blocks; it does not identify, start, or stop physical units.
    CAPACITY_PLAN_SMALL_BLOCK_ID: str = "small-fast-start"
    CAPACITY_PLAN_SMALL_BLOCK_LABEL: str = "Small fast-start set"
    CAPACITY_PLAN_SMALL_BLOCK_CAPACITY_MW: float = 15.0
    CAPACITY_PLAN_SMALL_STARTABLE_COUNT: int = 3
    CAPACITY_PLAN_SMALL_STARTUP_LEAD_MINUTES: int = 20
    CAPACITY_PLAN_SMALL_VERIFICATION_STATUS: str = "UNCONFIRMED"
    # Comma-separated per-block capacities. Empty means heavy capacity has not
    # been configured and no MW-specific heavy recommendation may be issued.
    CAPACITY_PLAN_HEAVY_BLOCKS_MW: str = ""
    CAPACITY_PLAN_HEAVY_STARTUP_LEAD_MINUTES: int = 60
    CAPACITY_PLAN_HEAVY_VERIFICATION_STATUS: str = "UNCONFIGURED"

    # The server PC uses plain HTTP to itself. Every other PC uses HTTPS, with a
    # certificate WGDSS makes unless T&TEC supplies one.
    HTTP_PORT: int = Field(8080, ge=1, le=65535)
    HTTPS_PORT: int = Field(8443, ge=1, le=65535)
    TLS_CERT_PATH: str = ""
    TLS_KEY_PATH: str = ""
    # Empty means the backups folder beside the database.
    BACKUP_DIR: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
        # Settings files outlive the settings they were written for.
        extra="ignore",
    )

    @classmethod
    def settings_customise_sources(
        cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings
    ):
        if DATA_DIR is None:
            return init_settings, env_settings, dotenv_settings
        installed = {
            "DATABASE_URL": f"sqlite:///{(DATA_DIR / 'wgdss.db').as_posix()}",
            "FORECAST_MODEL_DIR": str(DATA_DIR / "models"),
            "DATABASE_AUTO_CREATE": False,  # the program runs the migrations itself
            "CORS_ALLOWED_ORIGINS": "",
        }
        return (
            init_settings,
            env_settings,
            JsonConfigSettingsSource(settings_cls, json_file=DATA_DIR / "settings.json"),
            InitSettingsSource(settings_cls, init_kwargs=installed),
        )

    @model_validator(mode="after")
    def _use_paid_weather_addresses(self):
        if self.OPEN_METEO_API_KEY:
            for name in ("OPEN_METEO_BASE_URL", "OPEN_METEO_PREVIOUS_RUNS_URL"):
                if getattr(self, name) == type(self).model_fields[name].default:
                    paid = getattr(self, name).replace("https://", "https://customer-")
                    object.__setattr__(self, name, paid)
        return self

    @property
    def cors_allow_all_origins(self) -> bool:
        """True when the operator configured a wildcard origin.

        Reported separately so the application can act on the wildcard
        explicitly. Previously ``*`` was stripped from the origin list, which
        silently produced an empty allowlist and blocked every cross-origin
        request instead of permitting them.
        """
        return any(
            origin.strip() == "*"
            for origin in self.CORS_ALLOWED_ORIGINS.split(",")
        )

    @property
    def cors_origins(self) -> list[str]:
        """Explicitly listed origins, excluding any wildcard entry."""
        return [
            origin.strip()
            for origin in self.CORS_ALLOWED_ORIGINS.split(",")
            if origin.strip() and origin.strip() != "*"
        ]


settings = Settings()
