import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from analytics import (  # noqa: E402
    band, cdd, clean_daily, pct_of_normal, rain_band, summarise_window,
)

NORMALS = {
    "01-01": {"tmax": 30.0, "tmin": 20.0, "precip": 0.0},
    "01-02": {"tmax": 30.0, "tmin": 20.0, "precip": 2.0},
    "01-03": {"tmax": 30.0, "tmin": 20.0, "precip": 2.0},
}


def rows(*triples):
    return [{"date": d, "tmax": a, "tmin": b, "precip": c} for d, a, b, c in triples]


def test_cdd_counts_only_above_the_base():
    assert cdd(30.0, 22.0) == 2.0          # mean 26 -> 2 above the 24 base
    assert cdd(22.0, 18.0) == 0.0          # mean 20 -> nothing to cool
    assert cdd(24.0, 24.0) == 0.0          # exactly on the base is zero
    assert cdd(None, 20.0) is None


def test_pct_of_normal_refuses_a_zero_baseline():
    assert pct_of_normal(10.0, 5.0) == 200.0
    assert pct_of_normal(0.0, 5.0) == 0.0
    assert pct_of_normal(10.0, 0.0) is None   # no baseline, no percentage
    assert pct_of_normal(None, 5.0) is None


def test_clean_daily_drops_undated_rows_and_coerces_numbers():
    cleaned, dropped = clean_daily([
        {"date": "2026-01-01", "tmax": "31.5", "tmin": 21, "precip": None},
        {"tmax": 30.0},
        {"date": "2026-01-02", "tmax": "bad", "tmin": 20, "precip": 0},
    ])
    assert dropped == 1
    assert [r["date"] for r in cleaned] == ["2026-01-01", "2026-01-02"]
    assert cleaned[0]["tmax"] == 31.5 and cleaned[0]["precip"] is None
    assert cleaned[1]["tmax"] is None


def test_summarise_window_uses_only_days_present_on_both_sides():
    data = rows(
        ("2026-01-01", 32.0, 22.0, 0.0),   # +2.0 vs normal
        ("2026-01-02", 32.0, 22.0, 4.0),   # +2.0, twice the normal rain
        ("2026-01-04", 40.0, 30.0, 9.0),   # no normal for this day: skipped
    )
    s = summarise_window(data, NORMALS)
    assert s["days"] == 3
    assert s["days_with_temp"] == 2 and s["days_with_rain"] == 2
    assert s["mean_tmax"] == 32.0 and s["normal_tmax"] == 30.0
    assert s["tmax_anomaly"] == 2.0
    assert s["rain_mm"] == 4.0 and s["normal_rain_mm"] == 2.0
    assert s["rain_pct"] == 200.0
    assert s["hot_days"] == 0 and s["wet_days"] == 1


def test_summarise_window_reports_missing_data_instead_of_zero():
    s = summarise_window(rows(("2026-02-02", None, None, None)), NORMALS)
    assert s["mean_tmax"] is None and s["tmax_anomaly"] is None
    assert s["rain_pct"] is None and s["band"] == "no data"


def test_summarise_window_accepts_full_dates_in_normals():
    normals = {"2026-01-01": {"tmax": 30.0, "tmin": 20.0, "precip": 1.0}}
    s = summarise_window(rows(("2026-01-01", 31.0, 21.0, 1.0)), normals)
    assert s["tmax_anomaly"] == 1.0


def test_bands_are_ordered_and_two_sided():
    assert band(2.5) == "much warmer than normal"
    assert band(1.2) == "warmer than normal"
    assert band(0.0) == "near normal"
    assert band(-1.5) == "cooler than normal"
    assert band(-3.0) == "much cooler than normal"
    assert band(None) == "no data"
    assert rain_band(300.0) == "much wetter than normal"
    assert rain_band(100.0) == "near normal"
    assert rain_band(10.0) == "much drier than normal"
    assert rain_band(None) == "no baseline"


def test_hot_and_wet_days_use_their_own_thresholds():
    data = rows(("2026-01-01", 35.0, 25.0, 1.0), ("2026-01-02", 34.9, 25.0, 0.9))
    s = summarise_window(data, NORMALS)
    assert s["hot_days"] == 1     # 35.0 counts, 34.9 does not
    assert s["wet_days"] == 1     # 1.0 mm counts, 0.9 does not
