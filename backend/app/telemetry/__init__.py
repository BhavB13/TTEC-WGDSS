"""Live SCADA telemetry: read-only collection, cleaning and freshness.

Data flows one way::

    SCADA API -> raw readings (never edited) -> cleaned readings -> hourly means

Cleaned and hourly rows can always be rebuilt from the raw readings.
"""
