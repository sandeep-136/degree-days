import sys
from pathlib import Path

import datetime as dt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import ingest  # noqa: E402
from cities import CITIES  # noqa: E402


def block(dates, tmax=30.0, tmin=20.0, precip=0.0):
    return {"daily": {
        "time": dates,
        "temperature_2m_max": [tmax] * len(dates),
        "temperature_2m_min": [tmin] * len(dates),
        "precipitation_sum": [precip] * len(dates),
    }}


def test_merge_keeps_one_row_per_city_and_day():
    store, errors = {}, []
    payload = [block(["2026-01-01", "2026-01-02"]) for _ in CITIES]
    added = ingest.merge_observations(store, payload, errors)
    assert added == 2 * len(CITIES)
    assert errors == []
    assert set(store) == {c["slug"] for c in CITIES}
    assert store["bengaluru"]["2026-01-01"] == {"tmax": 30.0, "tmin": 20.0, "precip": 0.0}


def test_merge_records_a_location_count_mismatch():
    store, errors = {}, []
    ingest.merge_observations(store, [block(["2026-01-01"])], errors)
    assert errors and "expected" in errors[0]
    assert len(store) == 1          # it still stores what it did get


def test_merge_trims_history_to_the_keep_window():
    store, errors = {}, []
    start = dt.date(2025, 1, 1)
    dates = [(start + dt.timedelta(days=i)).isoformat() for i in range(ingest.KEEP_DAYS + 40)]
    ingest.merge_observations(store, [block(dates) for _ in CITIES], errors)
    assert len(store["delhi"]) == ingest.KEEP_DAYS
    assert max(store["delhi"]) == dates[-1]


def test_build_summary_covers_the_window_and_carries_the_series():
    store = {"delhi": {"2026-01-01": {"tmax": 32.0, "tmin": 22.0, "precip": 0.0},
                       "2025-12-01": {"tmax": 99.0, "tmin": 99.0, "precip": 0.0}}}
    normals = {"delhi": {"01-01": {"tmax": 30.0, "tmin": 20.0, "precip": 0.0}}}
    out = ingest.build_summary(store, normals, dt.date(2026, 1, 2))
    delhi = next(c for c in out["cities"] if c["slug"] == "delhi")
    assert out["window"] == {"start": "2025-12-04", "end": "2026-01-02", "days": 30}
    assert delhi["days_with_temp"] == 1          # the December row is outside the window
    assert delhi["tmax_anomaly"] == 2.0
    assert [p["date"] for p in delhi["series"]] == ["2026-01-01"]


def test_build_summary_has_a_row_for_every_city():
    out = ingest.build_summary({}, {}, dt.date(2026, 1, 2))
    assert len(out["cities"]) == len(CITIES)
    assert all(c["days_with_temp"] == 0 for c in out["cities"])
    assert all(c["band"] == "no data" for c in out["cities"])
