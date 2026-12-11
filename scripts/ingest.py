#!/usr/bin/env python3
"""Daily ingest: pull recent daily weather for every city, then rebuild the summary.

One request covers all cities (Open-Meteo accepts comma-separated coordinates),
so the scheduled run is a single call plus a summary pass over the stored data.
Observations accumulate in data/observations.json, which is what makes the
dashboard survive a restart: the file is committed, not rebuilt from scratch.
"""
import datetime as dt
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analytics import clean_daily, summarise_window  # noqa: E402
from cities import CITIES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
API = "https://api.open-meteo.com/v1/forecast"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
PAST_DAYS = 92          # covers the 30-day window even if a run is missed
KEEP_DAYS = 400         # how much history stays in observations.json
WINDOW_DAYS = 30        # the window the dashboard reports on


def fetch_recent():
    query = urllib.parse.urlencode({
        "latitude": ",".join(str(c["lat"]) for c in CITIES),
        "longitude": ",".join(str(c["lon"]) for c in CITIES),
        "past_days": PAST_DAYS,
        "forecast_days": 1,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "Asia/Kolkata",
    })
    req = urllib.request.Request(API + "?" + query, headers={"User-Agent": "degree-days/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read())


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def merge_observations(store, payload, errors):
    """Fold the API response into the stored per-city day map."""
    if not isinstance(payload, list):
        payload = [payload]
    if len(payload) != len(CITIES):
        errors.append("expected %d locations, got %d" % (len(CITIES), len(payload)))
    added = 0
    for city, block in zip(CITIES, payload):
        daily = (block or {}).get("daily") or {}
        times = daily.get("time") or []
        raw = [
            {"date": times[i], "tmax": (daily.get("temperature_2m_max") or [None] * len(times))[i],
             "tmin": (daily.get("temperature_2m_min") or [None] * len(times))[i],
             "precip": (daily.get("precipitation_sum") or [None] * len(times))[i]}
            for i in range(len(times))
        ]
        rows, dropped = clean_daily(raw)
        if dropped:
            errors.append("%s: dropped %d rows without a date" % (city["slug"], dropped))
        days = store.setdefault(city["slug"], {})
        for r in rows:
            days[r["date"]] = {"tmax": r["tmax"], "tmin": r["tmin"], "precip": r["precip"]}
            added += 1
        if len(days) > KEEP_DAYS:
            for old in sorted(days)[:-KEEP_DAYS]:
                del days[old]
    return added


def build_summary(store, normals, window_end):
    start = window_end - dt.timedelta(days=WINDOW_DAYS - 1)
    cities_out = []
    for city in CITIES:
        days = store.get(city["slug"], {})
        rows = [dict(date=d, **days[d]) for d in sorted(days) if start.isoformat() <= d <= window_end.isoformat()]
        norm = normals.get(city["slug"], {})
        summary = summarise_window(rows, norm)
        series = []
        for r in rows:
            n = norm.get(r["date"][5:]) or {}
            series.append({
                "date": r["date"],
                "tmax": r["tmax"],
                "tmin": r["tmin"],
                "precip": r["precip"],
                "normal_tmax": n.get("tmax"),
            })
        cities_out.append(dict(city, series=series, **summary))
    return {"window": {"start": start.isoformat(), "end": window_end.isoformat(), "days": WINDOW_DAYS},
            "cities": cities_out}


def main():
    errors = []
    today = dt.datetime.now(IST).date()
    window_end = today - dt.timedelta(days=1)      # last complete day
    store = load_json(DATA / "observations.json", {"cities": {}}) or {"cities": {}}
    cities_store = store.setdefault("cities", {})
    try:
        payload = fetch_recent()
    except Exception as exc:  # noqa: BLE001 - keep the stored data, report the failure
        errors.append("fetch failed: %s" % str(exc)[:160])
        payload = None
    added = merge_observations(cities_store, payload, errors) if payload is not None else 0
    normals = (load_json(DATA / "normals.json", {}) or {}).get("cities", {})
    summary = build_summary(cities_store, normals, window_end)
    summary["generated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    summary["source"] = {
        "name": "Open-Meteo",
        "url": "https://open-meteo.com/",
        "licence": "CC BY 4.0",
        "model": "ERA5 reanalysis, archive for the baseline years and the forecast endpoint for recent days",
    }
    summary["baseline"] = (load_json(DATA / "normals.json", {}) or {}).get("baseline", {})
    DATA.mkdir(exist_ok=True)
    (DATA / "observations.json").write_text(json.dumps({"cities": cities_store}, separators=(",", ":")), encoding="utf-8")
    (DATA / "summary.json").write_text(json.dumps(summary, separators=(",", ":")), encoding="utf-8")
    runs = load_json(DATA / "runs.json", {"runs": []}) or {"runs": []}
    runs["runs"] = (runs.get("runs") or [])[-(KEEP_DAYS - 1):] + [{
        "at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "cities": len(CITIES),
        "days_read": added,
        "errors": errors,
    }]
    (DATA / "runs.json").write_text(json.dumps(runs, separators=(",", ":")), encoding="utf-8")
    print("cities=%d days_read=%d window=%s..%s errors=%d" % (len(CITIES), added, summary["window"]["start"], summary["window"]["end"], len(errors)))
    for e in errors[:5]:
        print("  " + e)


if __name__ == "__main__":
    main()
