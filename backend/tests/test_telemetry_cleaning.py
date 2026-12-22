from datetime import datetime, timedelta

import pytest

from app.telemetry.cleaning import RawPoint, clean_series, hourly_mean
from app.services.scada_data_contract import TAG_DEFINITIONS
from app.telemetry.fields import DEFAULT_RULES, DEFAULT_TAGS, DEMAND

T0 = datetime(2026, 6, 1, 12, 0)
RULE = DEFAULT_RULES[DEMAND]


def series(values, quality="good", step=1):
    return [
        RawPoint(T0 + timedelta(minutes=i * step), T0 + timedelta(minutes=i * step), v, quality, i)
        for i, v in enumerate(values)
    ]


def judged(values, **kwargs):
    return [(item.status, item.flags) for item in clean_series(series(values, **kwargs), RULE)]


def test_normal_readings_pass_untouched():
    assert judged([1000, 1003, 1001, 1006]) == [("GOOD", [])] * 4


def test_isolated_spike_is_rejected_and_neighbours_kept():
    result = judged([1000, 1002, 0, 1003, 1001])
    assert result[2] == ("REJECTED", ["isolated_spike"])
    assert [status for status, _ in result].count("GOOD") == 4


def test_sustained_drop_is_kept_as_a_real_event():
    result = judged([1000, 1002, 700, 698, 701])
    assert result[2] == ("GOOD", ["level_shift"])
    assert all(status == "GOOD" for status, _ in result)


def test_blackout_to_zero_is_not_cleaned_away():
    result = judged([1000, 1002, 0, 0, 0])
    assert all(status == "GOOD" for status, _ in result)


def test_fast_ramp_in_one_direction_is_kept():
    assert all(status == "GOOD" for status, _ in judged([1000, 1100, 1200, 1300, 1302]))


def test_newest_jump_waits_for_confirmation():
    assert judged([1000, 1002, 1300])[-1] == ("SUSPECT", ["unconfirmed_jump"])


@pytest.mark.parametrize(
    ("value", "quality", "flag"),
    [(None, "good", "no_value"), (-5, "good", "out_of_range"), (9999, "good", "out_of_range"),
     (1001, "bad", "source_quality_bad")],
)
def test_impossible_readings_are_rejected(value, quality, flag):
    points = series([1000, 1001, 1002])
    points[1] = RawPoint(points[1].observed_at, points[1].received_at, value, quality, 1)
    result = clean_series(points, RULE)
    assert (result[1].status, result[1].flags) == ("REJECTED", [flag])


def test_reading_from_the_future_is_rejected():
    point = RawPoint(T0 + timedelta(hours=1), T0, 1000, "good")
    assert clean_series([point], RULE)[0].flags == ["timestamp_in_future"]


def test_frozen_sensor_keeps_only_its_first_reading():
    result = judged([1000, 1003] + [1005] * 40 + [1010])
    assert result[2] == ("GOOD", [])
    assert all(item == ("REJECTED", ["stuck"]) for item in result[3:42])
    assert result[42][0] == "GOOD"


def test_short_repeat_is_not_frozen():
    assert all(status == "GOOD" for status, _ in judged([1005] * 20))


def test_corrected_reading_replaces_the_first_version():
    points = [RawPoint(T0, T0, 1000, "good", 1), RawPoint(T0, T0, 1004, "good", 2)]
    result = clean_series(list(reversed(points)), RULE)
    assert [item.value for item in result] == [1004]


def mean(points, **overrides):
    options = dict(
        max_gap=timedelta(minutes=10), normal_gap=timedelta(minutes=2), minimum_coverage=0.9
    )
    return hourly_mean(clean_series(points, RULE), T0, **{**options, **overrides})


def test_hourly_mean_is_time_weighted():
    # A steady climb from 1000 to 1060 averages 1030 however it is sampled.
    points = [
        RawPoint(T0 + timedelta(minutes=m), T0 + timedelta(minutes=m), 1000 + m, "good", m)
        for m in [*range(0, 10), 15, 20, 28, 36, 40, *range(45, 61)]
    ]
    result = mean(points)
    assert result.value == pytest.approx(1030)
    assert result.coverage == 1
    assert result.filled_minutes == 36


def test_long_gap_is_left_missing():
    values = series([1000 + i % 3 for i in range(61)])
    result = mean([p for p in values if not 20 <= p.observed_at.minute < 40 or p.observed_at.hour > 12])
    assert result.value is None
    assert result.status == "INCOMPLETE"
    assert result.coverage < 0.9


def test_hour_is_available_only_after_its_last_reading_arrived():
    points = series([1000 + i % 3 for i in range(61)])
    late = T0 + timedelta(hours=3)
    points[30] = RawPoint(points[30].observed_at, late, 1001, "good", 30)
    assert mean(points).available_at == late


def test_live_feed_and_file_imports_agree_on_tags():
    assert DEFAULT_TAGS == {item.snapshot_field: item.source_tag for item in TAG_DEFINITIONS}


def test_repeat_after_an_outage_is_not_called_frozen():
    late = [
        RawPoint(T0 + timedelta(minutes=m), T0 + timedelta(minutes=m), 1005, "good", m)
        for m in (0, 45, 46)
    ]
    assert all(item.status == "GOOD" for item in clean_series(late, RULE))


@pytest.mark.parametrize(
    ("unit", "value", "expected", "flags"),
    [
        ("MW", 1000, 1000, []),
        ("kW", 1_000_000, 1000, ["unit_converted"]),
        ("", 1000, 1000, ["unit_not_supplied"]),
        ("MVAr", 1000, 1000, ["unit_not_recognised"]),
    ],
)
def test_units_are_checked_and_converted(unit, value, expected, flags):
    item = clean_series([RawPoint(T0, T0, value, "good", 1, unit)], RULE)[0]
    assert item.value == expected
    assert item.flags == flags
    assert item.usable is (flags != ["unit_not_recognised"])


def test_hour_waits_for_the_reading_that_confirmed_a_jump():
    # The step at 13:00 is believed only once 13:01 agrees with it.
    points = series([1000 + i % 3 for i in range(60)] + [700, 701])
    assert mean(points).available_at == T0 + timedelta(minutes=61)


def test_hour_waits_for_the_reading_that_exposed_a_spike():
    points = series([1000 + i % 3 for i in range(59)] + [0, 1001, 1002])
    points = [
        RawPoint(p.observed_at, p.received_at + timedelta(hours=p.raw_id == 60), p.value, p.quality, p.raw_id)
        for p in points
    ]
    assert mean(points).available_at == T0 + timedelta(hours=2)
