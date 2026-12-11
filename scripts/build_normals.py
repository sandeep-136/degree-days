#!/usr/bin/env python3
"""Build the day-of-year climate normals the dashboard compares against.

One-off script: reads 2015-2024 daily data from the Open-Meteo archive for each
city and writes data/normals.json keyed by "MM-DD". Run it again only when the
baseline years should change, since a rebuild rewrites every normal.
"""
import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cities import CITIES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
START, END = "2015-01-01", "2024-12-31"
API = "https://archive-api.open-meteo.com/v1/archive"
BATCH = 5          # cities per request; the API keeps the input order
PAUSE = 8          # seconds between batches, to stay under the free rate limit


def fetch_batch(batch):
    query = urllib.parse.urlencode({
        "latitude": ",".join(str(c["lat"]) for c in batch),
        "longitude": ",".join(str(c["lon"]) for c in batch),
        "start_date": START, "end_date": END,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "Asia/Kolkata",
    })
    req = urllib.request.Request(API + "?" + query, headers={"User-Agent": "degree-days/1.0"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        payload = json.loads(resp.read())
    return payload if isinstance(payload, list) else [payload]


def fold(city, block, out):
    daily = block["daily"]
    buckets = {}
    for i, date in enumerate(daily["time"]):
        key = date[5:]
        tmax = daily["temperature_2m_max"][i]
        tmin = daily["temperature_2m_min"][i]
        precip = daily["precipitation_sum"][i]
        if tmax is None or tmin is None:
            continue
        b = buckets.setdefault(key, {"tmax": [], "tmin": [], "precip": []})
        b["tmax"].append(tmax)
        b["tmin"].append(tmin)
        if precip is not None:
            b["precip"].append(precip)
    out[city["slug"]] = {
        key: {
            "tmax": round(sum(v["tmax"]) / len(v["tmax"]), 2),
            "tmin": round(sum(v["tmin"]) / len(v["tmin"]), 2),
            "precip": round(sum(v["precip"]) / len(v["precip"]), 2) if v["precip"] else 0.0,
            "years": len(v["tmax"]),
        }
        for key, v in buckets.items()
    }


def main():
    out = {}
    for i in range(0, len(CITIES), BATCH):
        batch = CITIES[i:i + BATCH]
        blocks = fetch_batch(batch)
        if len(blocks) != len(batch):
            raise SystemExit("expected %d blocks, got %d" % (len(batch), len(blocks)))
        for city, block in zip(batch, blocks):
            fold(city, block, out)
            print("%-14s %d day-of-year normals" % (city["slug"], len(out[city["slug"]])))
        if i + BATCH < len(CITIES):
            time.sleep(PAUSE)
    DATA.mkdir(exist_ok=True)
    payload = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "baseline": {"start": START, "end": END, "source": "Open-Meteo archive (ERA5)"},
        "cities": out,
    }
    (DATA / "normals.json").write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print("wrote data/normals.json")


if __name__ == "__main__":
    main()
