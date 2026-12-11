"""Pure functions behind the dashboard: anomalies, degree days, categories.

Kept free of network and file access so the tests can pin every number.
"""
from statistics import mean

# Cooling degree days are counted above this daily mean temperature. 24 C is the
# usual Indian comfort baseline; it is a choice, and the method page says so.
CDD_BASE = 24.0
HOT_DAY = 35.0          # a day whose maximum reaches this is a hot day
WET_DAY = 1.0           # a day with at least this much rain is a wet day

# Bands are this project's own thresholds, not IMD's, and the dashboard says so.
# Temperature is judged on the anomaly in degrees Celsius, rainfall on percent of
# normal, because a millimetre anomaly means nothing without its baseline.
TEMP_BANDS = [(2.0, "much warmer than normal"), (1.0, "warmer than normal"),
              (-1.0, "near normal"), (-2.0, "cooler than normal")]
RAIN_BANDS = [(150.0, "much wetter than normal"), (120.0, "wetter than normal"),
              (80.0, "near normal"), (50.0, "drier than normal")]


def clean_daily(days):
    """Drop rows without a date, coerce numbers, keep order.

    Returns (rows, dropped) where rows hold date/tmax/tmin/precip as floats or
    None, and dropped counts the rows thrown away.
    """
    rows, dropped = [], 0
    for d in days:
        date = (d or {}).get("date")
        if not date:
            dropped += 1
            continue
        row = {"date": str(date)}
        for key, src in (("tmax", "tmax"), ("tmin", "tmin"), ("precip", "precip")):
            v = d.get(src)
            try:
                row[key] = None if v is None else float(v)
            except (TypeError, ValueError):
                row[key] = None
        rows.append(row)
    return rows, dropped


def cdd(tmax, tmin, base=CDD_BASE):
    """Cooling degree days for one day, from the mean of max and min."""
    if tmax is None or tmin is None:
        return None
    return max(0.0, (float(tmax) + float(tmin)) / 2.0 - base)


def summarise_window(rows, normals):
    """Aggregate a window of days against the day-of-year normals.

    normals maps "MM-DD" (or a full date) to {"tmax", "tmin", "precip"} or None.
    Days missing from either side are skipped, and the counts say how many were
    used, so a thin window is visible instead of silently averaged.
    """
    used_t, used_p, used_c = 0, 0, 0
    tmax_sum = normal_t_sum = 0.0
    rain_sum = normal_p_sum = 0.0
    cdd_sum = normal_cdd_sum = 0.0
    hot = wet = 0
    for r in rows:
        n = normals.get(r["date"]) or normals.get(r["date"][5:])
        if r["tmax"] is not None and n and n.get("tmax") is not None:
            tmax_sum += r["tmax"]
            normal_t_sum += n["tmax"]
            used_t += 1
            if r["tmax"] >= HOT_DAY:
                hot += 1
        if r["precip"] is not None and n and n.get("precip") is not None:
            rain_sum += r["precip"]
            normal_p_sum += n["precip"]
            used_p += 1
            if r["precip"] >= WET_DAY:
                wet += 1
        c = cdd(r["tmax"], r["tmin"])
        if c is not None:
            cdd_sum += c
            if n and n.get("tmax") is not None and n.get("tmin") is not None:
                normal_cdd_sum += cdd(n["tmax"], n["tmin"])
                used_c += 1
    out = {
        "days": len(rows),
        "days_with_temp": used_t,
        "days_with_rain": used_p,
        "mean_tmax": round(tmax_sum / used_t, 2) if used_t else None,
        "normal_tmax": round(normal_t_sum / used_t, 2) if used_t else None,
        "rain_mm": round(rain_sum, 1) if used_p else None,
        "normal_rain_mm": round(normal_p_sum, 1) if used_p else None,
        "cdd": round(cdd_sum, 1) if used_t else None,
        "normal_cdd": round(normal_cdd_sum, 1) if used_c else None,
        "hot_days": hot if used_t else None,
        "wet_days": wet if used_p else None,
    }
    out["tmax_anomaly"] = _diff(out["mean_tmax"], out["normal_tmax"])
    out["rain_pct"] = pct_of_normal(out["rain_mm"], out["normal_rain_mm"])
    out["cdd_pct"] = pct_of_normal(out["cdd"], out["normal_cdd"])
    out["band"] = band(out["tmax_anomaly"])
    out["rain_band"] = rain_band(out["rain_pct"])
    return out


def _diff(a, b):
    if a is None or b is None:
        return None
    return round(a - b, 2)


def pct_of_normal(actual, normal):
    """Percent of normal, or None when there is no usable baseline.

    A normal of zero makes the ratio meaningless, so it returns None rather
    than a huge number, and the dashboard shows a dash.
    """
    if actual is None or normal is None or normal <= 0:
        return None
    return round(actual / normal * 100.0, 0)


def band(tmax_anomaly):
    """Label a temperature anomaly, in degrees, with this project's own bands."""
    if tmax_anomaly is None:
        return "no data"
    for cut, label in TEMP_BANDS:
        if tmax_anomaly >= cut:
            return label
    return "much cooler than normal"


def rain_band(rain_pct):
    """Label rainfall as a percent of normal."""
    if rain_pct is None:
        return "no baseline"
    for cut, label in RAIN_BANDS:
        if rain_pct >= cut:
            return label
    return "much drier than normal"
