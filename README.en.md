# dsh-openmeteo-cropwat

Fetch multi-year monthly weather normals from the Open-Meteo archive and write them out as daily, monthly and 12-month climate CSVs.

[![CI](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/actions/workflows/ci.yml/badge.svg)](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE) [![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml) [![DSH skill](https://img.shields.io/badge/DeepSeek%20Harness-skill-6f42c1.svg)](SKILL.md)

[简体中文](README.md) | English

> **What it covers** — give it city names or coordinates and it returns daily weather back to 1940-01-01, aggregated into daily, monthly and 12-month normal tables.
> **Requirements** — Windows 10/11, macOS 12+, Linux; Python **3.10 or newer**, no third-party packages, no API key, no sign-up.
> **Network** — reach `archive-api.open-meteo.com` and `geocoding-api.open-meteo.com`; behind a proxy, set the standard `HTTPS_PROXY` / `HTTP_PROXY`.
> **Data basis** — ECMWF ERA5 / ERA5-Land / IFS reanalysis on a ~9–28 km grid, **not station observations**.
> **Licence** — MIT for the code; the weather and geocoding data carry their own licences, see section 8.

Commands below assume Windows PowerShell; on Linux/macOS swap the paths for your own.

## 1. Why it exists

The Open-Meteo archive is free, needs no key and goes back to 1940 with daily values. But fetching it for a batch of cities, stitching years together and turning it into monthly and multi-year monthly means still means writing a pile of glue code:

- city names must be geocoded first, and small towns are often missing;
- each request covers one date range, so 30 years has to be split into chunks;
- the free tier has a quota, and a batch that hits the limit halfway through has to start over;
- wind, sunshine and radiation arrive in different units, and daily → monthly needs both means and totals.

`dsh-openmeteo-cropwat` compresses that into one command: give it names or coordinates, it pulls five-year chunks from the Open-Meteo archive and writes daily, monthly and 12-month normal CSVs plus a `manifest.json` recording the source, period and failures. Thirty-one counties in, thirty-one 12-row tables out.

| Step | By hand | This tool |
|---|---|---|
| Site lookup | Search a gazetteer / map, copy coordinates and elevation | Chinese city names are geocoded; if nothing matches it tells you to pass coordinates |
| Fetching | Download year by year or month by month, then stitch dates | Five-year chunks, all eight daily variables at once |
| Aggregation | Monthly means, then average the same month across years | Automatic, with fixed semantics (means vs totals kept apart) |
| Units | km/h → km/day, mm/day → mm/month | One set of column names and units out |
| Combining | Paste dozens of tables together | One combined table with site coordinates and elevation |
| Provenance | Memory and file names | `manifest.json` records source, model, period, sites and failures |

It is both a DeepSeek Harness skill (`SKILL.md`) and a standalone zero-dependency CLI — one implementation behind both.

## 2. What it actually does

```text
city names / coordinates / site-table CSV
        │  GeoNames geocoding (Chinese works)
        ▼
Open-Meteo Archive API (five-year chunks, 8 daily variables)
        │  daily → monthly → multi-year monthly mean
        ▼
daily CSV · monthly CSV · 12-month normal CSV · combined table · manifest.json
```

| Feature | So what |
|---|---|
| Eight daily variables in one request (max/min temp, humidity, wind, radiation, sunshine, rain, ET₀) | No stitching APIs together or aligning dates by hand |
| No key, no sign-up, standard library only (Python 3.10+) | Clone and run; nothing to install |
| Five-year chunks, header-driven quota pacing, 429 back-off | A 30-year single-site run does not die halfway on a rate limit |
| Chinese city names work, `name@lat,lon[,elev]` always works | Precise coordinates even where GeoNames has no entry |
| Daily, monthly and 12-month CSVs with consistent columns and units | Straight into a spreadsheet or database, no unit conversion |
| A failed site lands in `manifest.json#failures`, the batch continues | 29 of 31 sites still produce output |

## 3. Install

### 3.1 Option 1: as a DSH skill (recommended)

```bash
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git "$HOME/.dsh/skills/openmeteo-cropwat"
```

Windows PowerShell:

```powershell
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git "$env:USERPROFILE\.dsh\skills\openmeteo-cropwat"
```

The directory name must be `openmeteo-cropwat` (matching `name` in `SKILL.md`) or DSH will not load it. Restart the session, then just ask for historical weather for a city over 1991–2020.

When using the release zip: it unpacks to a top-level `dsh-openmeteo-cropwat-1.0.0` directory — rename it to `openmeteo-cropwat` before dropping it into `skills`, or it will not load either.

### 3.2 Option 2: as a CLI

```bash
# run it straight from the checkout (no install)
git clone https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git
cd dsh-openmeteo-cropwat
python scripts/fetch_weather.py --help

# or install it as a command
pip install "git+https://github.com/HeIIoAgain/dsh-openmeteo-cropwat.git"
openmeteo-cropwat --help
```

Python **3.10+**; no runtime dependencies. `requirements-dev.txt` only matters for tests and ruff.

### 3.3 Smoke-test the install

```bash
python scripts/fetch_weather.py --version
```

It should print `fetch_weather.py 1.0.0`. Then run `--dry-run` to confirm site resolution and the quota estimate — this step sends no data requests:

```bash
python scripts/fetch_weather.py --cities "40.8106,111.6522" --dry-run
```

## 4. Usage

### 4.1 Everyday commands

```bash
# the last 20 complete calendar years, two cities (Chinese names go through GeoNames)
python scripts/fetch_weather.py --cities "呼和浩特,包头" --years 20 --out out

# a fixed 1991–2020 baseline
python scripts/fetch_weather.py --cities "呼和浩特" --start 1991-01-01 --end 2020-12-31 --out out

# small places: pass coordinates, optionally with elevation
python scripts/fetch_weather.py --cities "阿拉善左旗@38.844,105.668,1051" --years 20 --out out

# batch mode from a site table
python scripts/fetch_weather.py --sites examples/sites.csv --start 1991-01-01 --end 2020-12-31 --out out

# resolve sites and estimate quota without fetching anything
python scripts/fetch_weather.py --cities "呼和浩特,包头" --years 20 --dry-run
```

`--years N` means the last N **complete** calendar years (the current year never counts) and overrides `--start/--end`.

### 4.2 A real run

Hohhot, 1991–2020, default `best_match`:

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
finished: 6 request(s), quota cost 626; output at ...\out
```

When the remaining quota runs low, an extra `quota low (remaining N), waiting Ns` line appears — that is the script waiting for the window to reset, not a hang.

### 4.3 Output layout

Each run writes three CSV sets (daily, monthly, 12-month normals), one file per site, plus a combined table and a `manifest.json`.

```text
out/
├── daily/<site>.csv      # date,tmax,tmin,rh,wind_kmh,rad_mj,sun_h,rain_mm,et0_mm
├── monthly/<site>.csv    # year,month,days,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm
├── cropwat/<site>.csv    # 12 rows: month,tmax,tmin,rh,wind_kmd,sun_h,rain_mm,et0_mm,years
├── cropwat_all.csv       # every site combined, with name/lat/lon/elev
└── manifest.json         # source, model, period, sites, failures
```

Aggregation semantics:

- in the monthly table, temperature, humidity, wind and sunshine are **daily means**; rainfall and ET₀ are **monthly totals**;
- the 12-month normal table averages the same calendar month across years, with `years` recording how many years contributed;
- a month without data is simply absent, and the combined table shows which site lost which month.

CSVs are UTF-8 with BOM and CRLF line endings, so Excel opens them with no mojibake; file names come from the site name (only `\ / : * ? " < > |` and whitespace are replaced), so Chinese names work on NTFS, APFS and ext4.

### 4.4 What is in the data

| Content | Daily column | Monthly column | Unit |
|---|---|---|---|
| Max / min temperature | `tmax` / `tmin` | `tmax` / `tmin` | °C |
| Relative humidity | `rh` | `rh` | % |
| Wind speed | `wind_kmh` | `wind_kmd` | km/h; km/day |
| Solar radiation | `rad_mj` | — | MJ/m² |
| Sunshine | `sun_h` | `sun_h` | hours/day |
| Rainfall | `rain_mm` | `rain_mm` | mm (daily total; monthly total) |
| Reference ET₀ | `et0_mm` | `et0_mm` | mm (daily total; monthly total) |

Wind changes unit between the daily and monthly tables — watch for that. The 12-month table keeps the monthly units and adds `years`.

The 12-month table follows the field order of CROPWAT's climate module:

| CROPWAT climate field | Column | Unit |
|---|---|---|
| Max temp | `tmax` | °C |
| Min temp | `tmin` | °C |
| Humidity | `rh` | % |
| Wind | `wind_kmd` | km/day |
| Sunshine | `sun_h` | hours/day |
| Rain | `rain_mm` | mm/month (mean of monthly totals) |
| ETo (reference) | `et0_mm` | mm/month |

CROPWAT recomputes ETo by FAO-56 from the table; `et0_mm` is there for cross-checking, and effective rainfall is derived by CROPWAT from `rain_mm`. A difference of a few percent is expected, not a bug.

## 5. Options, exit codes and quota

### 5.1 Options

| Option | Default | Meaning |
|---|---|---|
| `--cities` | empty | Comma-separated sites: `name`, `name@lat,lon`, `name@lat,lon,elev`, or bare `lat,lon`; ASCII and full-width commas both work |
| `--sites` | empty | Site table CSV; accepted columns: `name`/`name_cn`, `lat`/`latitude`, `lon`/`longitude`, `alt_m`/`elevation` |
| `--start` | `1991-01-01` | First day (inclusive) |
| `--end` | `2020-12-31` | Last day (inclusive) |
| `--years` | `0` | Last N complete calendar years, overriding `--start/--end` |
| `--model` | `best_match` | `best_match` (widest coverage, reaches today) or `era5` (single consistent source, ~6 days behind) |
| `--timezone` | `auto` | Timezone for daily aggregation; `auto` uses the site's local time |
| `--geocode-lang` | `zh` | Language of geocoding results |
| `--out` | `cropwat_weather` | Output directory, created if missing |
| `--pause` | `5` | Seconds between chunk requests; quota pacing may add more |
| `--dry-run` | off | Resolve sites and print coordinates/quota estimate only |
| `--version` | — | Print the version |

Environment: **nothing required, no key anywhere**. Two notes:

- standard `HTTPS_PROXY` / `HTTP_PROXY` / `NO_PROXY` are honoured (`urllib` default), handy behind a proxy;
- if a Windows console renders Chinese site names as question marks, set `PYTHONIOENCODING=utf-8`; the CSV files are unaffected.

### 5.2 Exit codes

| Code | Meaning |
|---|---|
| `0` | Every site succeeded, outputs written |
| `1` | Some sites failed (outputs still written, see `manifest.json#failures`), or bad input (no sites, malformed coordinates, geocoding found nothing — message on stderr) |
| `2` | Invalid command-line arguments (argparse's standard behaviour) |

### 5.3 Quota planning

Free tier: **600 calls/minute, 10,000 calls/day**; about **21 calls per site-year** (626 calls for one site over 30 years, measured).

| Scale | Estimated calls | Suggestion |
|---|---|---|
| 1 site × 30 years | ~630 | minutes |
| 10 sites × 30 years | ~6,300 | one day |
| 31 sites × 30 years | ~19,500 | split over two days, or shorten to 10 years |
| 31 sites × 10 years | ~6,500 | one day |

The script reads the remaining-quota headers and waits when fewer than 100 calls are left; a 429 triggers exponential back-off (60 s × attempt, up to 8 tries). It avoids the wall, but it will not split a batch for you.

## 6. Boundaries: what it does not do

- **Not station measurements.** The data is ECMWF ERA5 / ERA5-Land / IFS reanalysis on a ~9–28 km grid. Valleys, coastlines and broken terrain can be off by degrees and tens of millimetres; compare against a local station before serious analysis.
- **No project files for other software.** It produces weather tables only — no proprietary project formats, no business parameters or model settings.
- **No forecasts.** Historical archive only (1940-01-01 to today), no projections.
- **No bias correction or downscaling.** Grid values are passed through as-is; if you need finer spatial detail, use another source or post-process it yourself.
- **No quota planning for you.** The daily budget is yours to schedule; the script only avoids hitting the wall.
- **No keys, accounts or project data.** The repository contains no sites or years — everything comes in through arguments, so switching regions needs no code change.

## 7. Self-check and verification

Real-data sanity check (Hohhot, 1991–2020, `best_match`):

| Metric | This tool | Published normals |
|---|---|---|
| Annual rainfall | 403.8 mm | ≈ 400 mm |
| Annual mean temperature | 6.6 °C | ≈ 6.6 °C |
| Annual ET₀ | 1,086 mm | ≈ 1,090 mm |

With `--model era5` the same site gives 392.7 mm / 7.5 °C / 1,114 mm — same place, different reanalysis source; differences of this size are expected. Pin `era5` for reproducible citations, stay on `best_match` to reach the current day. If a value deviates by more than 20%, check the geocoding first.

Code-side checks (dev dependencies required):

```bash
python -m ruff check .
python -m unittest discover -s tests -v
```

The unit tests are fully offline (no requests): parsing, tokenising, monthly aggregation semantics (means vs totals), null handling, missing months, CLI contract and repository hygiene. GitHub Actions runs the same checks on Python 3.10 / 3.11 / 3.12, plus a job that builds the sdist/wheel and runs the console script after installing it.

## 8. Data source, licence and citation

- Weather data: [Open-Meteo](https://open-meteo.com/) (`archive-api.open-meteo.com`), backed by ECMWF ERA5 / ERA5-Land / IFS reanalysis, licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). **Credit Open-Meteo and ECMWF when you republish results.**
- Geocoding: [GeoNames](https://www.geonames.org/) via `geocoding-api.open-meteo.com`, CC BY 4.0.
- Code: [MIT](LICENSE) © 2026 HeIIoAgain.

The data licence is separate from this repository's MIT licence; the repo contains fetch and aggregation code only. When citing results in a paper or report, state the data source, the model (`best_match` / `era5`) and the baseline period so others can reproduce it.

## 9. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Geocoding finds nothing / matches an airport | GeoNames coverage of small towns is poor, and names repeat | Pass `name@lat,lon,elev` and verify the coordinates yourself |
| The 12-month table has fewer than 12 rows | Some months are missing in that period | Check `manifest.json` and the combined table; switch `--model` or shorten the period |
| `HTTP Error 429` | Free-tier rate limit | The script backs off 60 s × attempt; otherwise wait for the window or split the batch |
| It prints `quota low` and pauses | Fewer than 100 calls left; waiting for the window to reset | Expected, not a hang; raise `--pause` or split the batch |
| Chinese site names show as question marks in a Windows console | Console encoding is not UTF-8 | `set PYTHONIOENCODING=utf-8`; CSVs are unaffected |
| Timeouts behind a corporate proxy | Proxy not used | Set `HTTPS_PROXY` / `HTTP_PROXY` / `NO_PROXY`; `urllib` honours them |
| A date before 1940 returns 400 | The archive starts at 1940-01-01 | Move `--start` to 1940 or later |

## Download and licence

- Release and notes: [v1.0.0](https://github.com/HeIIoAgain/dsh-openmeteo-cropwat/releases/tag/v1.0.0)
- Code licence: [MIT](LICENSE) © 2026 HeIIoAgain; data licences in section 8.

---

Chinese version: [README.md](README.md)
