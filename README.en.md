# dsh-openmeteo-cropwat

Pull Open-Meteo historical weather for a list of sites and turn it into the 12-month climate
normals that CROPWAT's climate/ETo module expects — in one command.

[![CI](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/actions/workflows/ci.yml/badge.svg)](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml) [![DSH skill](https://img.shields.io/badge/DeepSeek%20Harness-skill-6f42c1.svg)](SKILL.md)

[简体中文](README.md) | English

## The problem

CROPWAT wants twelve monthly values per site: max/min temperature, relative humidity, wind
(km/day), sunshine hours, monthly rainfall and reference ET₀, averaged over many years. Those
numbers exist in climate yearbooks, but copying them out for a few dozen counties — converting
units, averaging by hand, redoing it when someone asks for a different baseline period — eats days.

This tool compresses that into one command. Give it city names or coordinates; it fetches the
daily series from the Open-Meteo archive in five-year chunks and writes three CSVs (daily,
monthly, CROPWAT normals) plus a `manifest.json` that records the source, the period and any
failed sites. Thirty-one sites in, thirty-one paste-ready 12-row tables out.

It works both as a DeepSeek Harness skill (`SKILL.md`) and as a standalone CLI with no
third-party dependencies.

## Boundaries (what it does not do)

- **Not station measurements.** The data is ECMWF ERA5 / ERA5-Land / IFS reanalysis on a
  ~9–28 km grid. Valleys, coastlines and broken terrain can be off by degrees and tens of
  millimetres; compare against a local station before you use it for design or research.
- **No CROPWAT project files.** It produces the climate table only — no `.PEM`/`.CRM`, no crops,
  soils or irrigation schedules. The journey ends at CROPWAT's
  "Climate/ETo → enter rainfall, temperature, humidity, wind, sunshine".
- **No forecasts.** Historical archive only (1940-01-01 to today), no projections.
- **No ET₀ recalculation.** `et0_mm` is the API's FAO-56 reference value, for cross-checking;
  CROPWAT recomputes ET₀ its own way from the climate table, so a few percent of difference is
  expected, not a bug.
- **No quota planning for you.** The free tier allows 10,000 calls/day; 31 sites × 30 years is
  about 19,500. The script paces itself, but whether it finishes today is your call.

## Features

| Feature | So what |
|---|---|
| Eight daily variables in one request (temps, humidity, wind, radiation, sunshine, rain, ET₀) | No stitching APIs together or aligning dates by hand |
| No API key, standard library only (Python 3.10+) | Clone and run; nothing to install |
| Five-year chunks, header-driven quota pacing, 429 back-off | A 30-year run does not die halfway through on a rate limit |
| Chinese city names work, `name@lat,lon[,elev]` always works | Precise coordinates even where GeoNames has no entry |
| CROPWAT-ready 12 rows, columns and units already aligned | Paste into the climate module, no unit conversion |
| A failed site lands in `manifest.json#failures`, the batch continues | 29 of 31 sites still produce output |

## Install

### Option 1: as a DSH skill (recommended)

```bash
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git "$HOME/.dsh/skills/openmeteo-cropwat"
```

PowerShell:

```powershell
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git "$env:USERPROFILE\.dsh\skills\openmeteo-cropwat"
```

The directory name must be `openmeteo-cropwat` (matching `name` in `SKILL.md`) or DSH will not
load it. Restart the session and ask for a CROPWAT climate table for a city.

### Option 2: as a CLI

```bash
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git
cd dsh-openmeteo-cropwat
python scripts/fetch_weather.py --help

# or install it as a command
pip install "git+https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git"
openmeteo-cropwat --help
```

Python **3.10+**; no runtime dependencies.

## Usage

```bash
# last 20 complete calendar years, two cities (Chinese names go through GeoNames)
python scripts/fetch_weather.py --cities "呼和浩特,包头" --years 20 --out out

# the 1991–2020 baseline CROPWAT usually wants
python scripts/fetch_weather.py --cities "呼和浩特" --start 1991-01-01 --end 2020-12-31 --out out

# small place names: pass coordinates, optionally with elevation
python scripts/fetch_weather.py --cities "阿拉善左旗@38.844,105.668,1051" --years 20 --out out

# batch mode from a site table
python scripts/fetch_weather.py --sites examples/sites.csv --start 1991-01-01 --end 2020-12-31 --out out

# resolve sites and estimate quota without fetching anything
python scripts/fetch_weather.py --cities "呼和浩特,包头" --years 20 --dry-run
```

A real run (Hohhot, 1991–2020, default `best_match`):

```text
$ python scripts/fetch_weather.py --cities "呼和浩特@40.8106,111.6522,1051" --start 1991-01-01 --end 2020-12-31 --out out
1 site(s), 1991-01-01 ~ 2020-12-31, model=best_match, timezone=auto
estimated quota cost ~630 calls (free tier: 10,000/day, 600/minute; the script paces itself)
[1/1] 呼和浩特
    1991-01-01 ~ 1995-12-31: 1826 days
    1996-01-01 ~ 2000-12-31: 1827 days
    2001-01-01 ~ 2005-12-31: 1826 days
    2006-01-01 ~ 2010-12-31: 1826 days
    2011-01-01 ~ 2015-12-31: 1826 days
    2016-01-01 ~ 2020-12-31: 1827 days
    done: 10958 days, 360 months, 12 normal rows
finished: 6 request(s), quota cost 626; output at /path/to/out
```

When the remaining quota gets low, an extra `quota low (remaining N), waiting Ns` line appears —
that is the script waiting for the window to reset, not a hang.

Output sample:

```text
$ head -3 out/cropwat/呼和浩特.csv
month,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm,years
1,-5.34,-17.43,51.29,171.08,8.62,3.54,24.15,30
2,-0.03,-13.05,45.08,202.65,9.24,5.69,38.45,30
```

All twelve rows are what CROPWAT's climate module asks for; `years=30` is the averaging period.
A month without data is simply absent, and `cropwat_all.csv` shows which site lost which month.

### Output layout

```text
out/
├── daily/<site>.csv      # date,tmax,tmin,rh,wind_kmh,rad_mj,sun_h,rain_mm,et0_mm
├── monthly/<site>.csv    # year,month,days,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm
├── cropwat/<site>.csv    # 12 rows: month,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm,years
├── cropwat_all.csv       # every site combined, with name/lat/lon/elev
└── manifest.json         # source, model, period, sites, failures
```

In `monthly`, temperatures/humidity/wind/sunshine are daily means while rainfall and ET₀ are
monthly totals; `cropwat` then averages the same calendar month across years. CSVs are UTF-8 with
BOM and CRLF line endings, so Excel opens them without mojibake.

### CROPWAT field mapping

| CROPWAT climate field | Column | Unit |
|---|---|---|
| Max temp | `tmax` | °C |
| Min temp | `tmin` | °C |
| Humidity | `rh` | % |
| Wind | `wind_kmd` | km/day |
| Sunshine | `sun_h` | hours/day |
| Rain | `rain_mm` | mm/month (multi-year mean of the monthly total) |
| ETo (reference) | `et0_mm` | mm/month |

## Options, exit codes, environment

| Option | Default | Meaning |
|---|---|---|
| `--cities` | empty | Comma-separated sites: `name`, `name@lat,lon`, `name@lat,lon,elev`, or bare `lat,lon`; both ASCII and full-width commas work |
| `--sites` | empty | Site table CSV; accepted columns: `name`/`name_cn`, `lat`/`latitude`, `lon`/`longitude`, `alt_m`/`elevation` |
| `--start` | `1991-01-01` | First day (inclusive) |
| `--end` | `2020-12-31` | Last day (inclusive) |
| `--years` | `0` | Last N **complete** calendar years, overriding `--start/--end`; the current year is never counted |
| `--model` | `best_match` | `best_match` (widest coverage, reaches today) or `era5` (single consistent source, ~6 days behind) |
| `--timezone` | `auto` | Timezone for daily aggregation; `auto` uses the site's local time |
| `--geocode-lang` | `zh` | Language of geocoding results |
| `--out` | `cropwat_weather` | Output directory, created if missing |
| `--pause` | `5` | Seconds between chunk requests; quota pacing may add more |
| `--dry-run` | off | Resolve sites and print coordinates/quota estimate only |
| `--version` | — | Print the version |

Exit codes:

| Code | Meaning |
|---|---|
| `0` | Every site succeeded, outputs written |
| `1` | Some sites failed (outputs still written, see `manifest.json#failures`), or bad input (no sites, malformed coordinates, geocoding found nothing) |
| `2` | Invalid command-line arguments (argparse's standard behaviour) |

Environment: **none required, no key anywhere**. Two notes:

- Standard `HTTPS_PROXY` / `HTTP_PROXY` / `NO_PROXY` are honoured (`urllib` default), handy behind
  a corporate proxy;
- If a Windows console renders Chinese site names as question marks, set `PYTHONIOENCODING=utf-8`;
  the CSV files are unaffected.

## Quota planning

Free tier: **600 calls/minute, 10,000 calls/day**; about **21 calls per site-year** (626 calls for
one site over 30 years, measured).

| Scale | Estimated calls | Suggestion |
|---|---|---|
| 1 site × 30 years | ~630 | minutes |
| 10 sites × 30 years | ~6,300 | one day |
| 31 sites × 30 years | ~19,500 | split over two days, or shorten to 10 years |
| 31 sites × 10 years | ~6,500 | one day |

The script reads the remaining-quota headers and waits when fewer than 100 calls are left; a 429
triggers exponential back-off (60 s × attempt, up to 8 tries). It avoids the wall, but it will not
split a batch for you.

## Platform support

| Platform | Status |
|---|---|
| Windows 10 / 11 | ✅ primary environment; Chinese site names and BOM CSVs work in Excel as-is |
| macOS 12+ | ✅ Python 3.10+, nothing else needed |
| Linux (glibc / musl) | ✅ this is what CI runs on Ubuntu |

Standard library only (`urllib`, `csv`, `json`, `argparse`) — no compiled extensions, no platform
branches. Output files are named after the site (`slug()` only replaces `\ / : * ? " < > |` and
whitespace), which is fine on NTFS, APFS and ext4.

## Data source and attribution

- Weather data: [Open-Meteo](https://open-meteo.com/) (`archive-api.open-meteo.com`), backed by
  ECMWF ERA5 / ERA5-Land / IFS reanalysis, licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  **Credit Open-Meteo and ECMWF when you republish results.**
- Geocoding: [GeoNames](https://www.geonames.org/) via `geocoding-api.open-meteo.com`, CC BY 4.0.
- The data licence is separate from this repository's MIT licence; the repo contains fetch and
  aggregation code only.

## Verification

```bash
python -m ruff check .
python -m unittest discover -s tests -v
```

The unit tests are fully offline (no requests): parsing, tokenising, monthly aggregation semantics
(means vs totals), null handling, missing months, CLI contract and repository hygiene. Sanity check
against published climate values (Hohhot 1991–2020, `best_match`):

| Metric | This tool | Published normals |
|---|---|---|
| Annual rainfall | 403.8 mm | ≈ 400 mm |
| Annual mean temperature | 6.6 °C | ≈ 6.6 °C |
| Annual ET₀ | 1,086 mm | ≈ 1,090 mm |

With `--model era5` the same site gives 392.7 mm / 7.5 °C / 1,114 mm — same place, different
reanalysis source; differences of this size are expected. Pin `era5` for reproducible citations,
stay on `best_match` to reach the current day.

## Licence

[MIT](LICENSE) © 2026 HeIIoAgain
