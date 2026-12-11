# Degree Days

How hot and how dry the last thirty days have been in twenty Indian cities,
each compared with its own 2015-2024 normal.

Live: https://sandeep-136.github.io/degree-days/

## What it is

A small data product with a daily job behind it. Every morning at 08:00 IST a
scheduled GitHub Action pulls the last 92 days of daily weather for twenty
Indian cities, merges them into a stored history, and rebuilds a summary over
the last 30 complete days. The site reads that summary, so every number on it
was produced by the job, not typed in.

Three screens:

- **Overview** (`index.html`): the window, four headline counts, a ranked bar
  chart of temperature anomaly (switchable to driest and to cooling demand), a
  table of all twenty cities, and the scan log.
- **City** (`city.html?city=kochi`): one city's daily maximum against its
  normal band, its daily rain, and the window in numbers.
- **Method** (`method.html`): where the data comes from, how each measure is
  computed, and what the numbers cannot tell you.

## Data

Source: [Open-Meteo](https://open-meteo.com/), which serves ERA5 reanalysis.
Recent days come from the forecast endpoint's `past_days` window; the baseline
comes from the archive endpoint. Open-Meteo data is CC BY 4.0 and every page
credits it.

Baseline: for each city and each calendar day, the mean daily maximum, minimum
and rainfall over 2015-01-01 to 2024-12-31. Built once by
`scripts/build_normals.py` and stored in `data/normals.json`.

The API is keyless, so nothing here needs an account or a secret.

## Measures

| measure | how it is computed |
| --- | --- |
| Anomaly | mean daily maximum over the window minus the mean of the same days' normals, in °C |
| Rain against normal | total rainfall in the window as a percent of the normals' total; a zero normal gives a dash, not a percentage |
| Cooling days | per day, how far the mean of max and min sat above 24 °C, floored at zero, summed; compared with the normal's same sum |
| Hot day | daily maximum at or above 35 °C |
| Wet day | daily rainfall at least 1 mm |

The bands (±1 °C and ±2 °C for temperature, 80/120/150 % for rain) are this
project's own thresholds. They are not the India Meteorological Department's
categories.

## Layout

```
.github/workflows/daily.yml  cron 02:30 UTC (08:00 IST): tests, ingest, commit
scripts/cities.py            the twenty cities and their coordinates
scripts/analytics.py         pure functions: cleaning, cooling days, anomalies, bands
scripts/ingest.py            one request for all cities -> data/observations.json -> data/summary.json
scripts/build_normals.py     one-off: 2015-2024 day-of-year normals -> data/normals.json
assets/app.js                overview page and shared helpers
assets/city.js               city page charts and table
assets/method.js             fills the method page's dates
data/normals.json            day-of-year baselines (built once)
data/observations.json       400 days per city, the stored history
data/summary.json            the window the site reads
data/runs.json               scan log
tests/                       13 tests, no network
```

## Run it locally

```bash
python3 -m pytest tests -q
python3 scripts/ingest.py
python3 -m http.server 8000     # then open http://localhost:8000
```

`build_normals.py` is only needed when the baseline years change: it makes 4
archive requests (5 cities each) and rewrites every normal.

## What this is not

- ERA5 is a grid reanalysis (roughly 25 km cells), not a station reading.
- Twenty cities is not India.
- A thirty-day window is short, and one wet week moves the rainfall percentage
  a long way.
- Ten years is a short climate baseline.

A project by Sandeep Sagar.
