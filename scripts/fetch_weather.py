#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""Fetch historical weather from Open-Meteo and build CROPWAT climate tables.

Data source: Open-Meteo Historical Weather API (ERA5 / ERA5-Land / IFS reanalysis,
1940 to present, free, no API key). The default model is ``best_match`` because it
has the widest variable coverage and reaches the current day.

Outputs daily series, monthly series, and a 12-row monthly-normal table that maps
directly onto CROPWAT's climate/ETo module.

Examples
--------
    python scripts/fetch_weather.py --cities "Hohhot,Baotou" --years 30 --out out
    python scripts/fetch_weather.py --cities "Alxa Left Banner@38.844,105.668" --years 20 --out out
    python scripts/fetch_weather.py --sites examples/sites.csv --start 1991-01-01 --end 2020-12-31 --out out
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

__version__ = "1.0.0"

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
USER_AGENT = f"openmeteo-cropwat/{__version__}"

# Daily variables CROPWAT needs, mapped to our column names.
DAILY_VARS = {
    "temperature_2m_max": "tmax",
    "temperature_2m_min": "tmin",
    "relative_humidity_2m_mean": "rh_mean",
    "wind_speed_10m_mean": "wind_kmh",
    "shortwave_radiation_sum": "rad_mj",
    "sunshine_duration": "sunshine_s",
    "precipitation_sum": "precip_mm",
    "et0_fao_evapotranspiration": "et0_mm",
}

# Rough quota cost per site-year, measured against the live API (30 years = 626 calls).
CALLS_PER_SITE_YEAR = 21

STATE = {"requests": 0, "cost": 0.0}


def log(msg: str) -> None:
    print(msg, flush=True)


def http_json(url: str, retries: int = 8) -> dict:
    """GET JSON with 429 back-off and proactive quota pacing."""
    last_error = None
    for attempt in range(retries):
        STATE["requests"] += 1
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=180) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                _pace(resp.headers)
                return body
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code == 429:
                wait = 60 * (attempt + 1)
                log(f"    rate limited (429), waiting {wait}s")
                time.sleep(wait)
                continue
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = exc
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"request failed after {retries} attempts: {last_error}")


def _pace(headers) -> None:
    """Sleep until the quota window resets when the remaining budget gets low."""
    remaining = headers.get("X-RateLimit-Remaining")
    reset = headers.get("X-RateLimit-Reset")
    cost = headers.get("X-RateLimit-Cost")
    if cost:
        try:
            STATE["cost"] += float(cost)
        except ValueError:
            pass
    if remaining is None or reset is None:
        return
    try:
        left, reset_at = float(remaining), float(reset)
    except ValueError:
        return
    if left < 100:
        wait = max(0.0, reset_at - time.time()) + 3
        if wait > 0:
            log(f"    quota low (remaining {left:.0f}), waiting {wait:.0f}s")
            time.sleep(wait)


def geocode(name: str, lang: str = "zh") -> dict | None:
    qs = urllib.parse.urlencode({"name": name, "count": 1, "language": lang, "format": "json"})
    try:
        data = http_json(GEOCODE + "?" + qs)
    except RuntimeError as exc:
        log(f"    geocoding failed: {exc}")
        return None
    hits = data.get("results") or []
    if not hits:
        return None
    r = hits[0]
    return {
        "name": r["name"],
        "lat": r["latitude"],
        "lon": r["longitude"],
        "elev": r.get("elevation"),
        "admin": r.get("admin1") or "",
        "country": r.get("country") or "",
    }


def parse_site(token: str, lang: str = "zh") -> dict | None:
    """Parse ``city``, ``name@lat,lon[,elev]``, or bare ``lat,lon``."""
    token = token.strip()
    if not token:
        return None
    if "@" in token:
        label, coords = token.split("@", 1)
        parts = [p.strip() for p in re.split(r"[,，]", coords) if p.strip()]
        if len(parts) < 2:
            raise ValueError(f"bad coordinate syntax: {token!r} (expected name@lat,lon[,elev])")
        lat, lon = float(parts[0]), float(parts[1])
        elev = float(parts[2]) if len(parts) > 2 else None
        return {"name": label.strip() or f"{lat:.3f}_{lon:.3f}", "lat": lat, "lon": lon,
                "elev": elev, "admin": "", "country": ""}
    if re.fullmatch(r"-?\d+(\.\d+)?\s*[,，]\s*-?\d+(\.\d+)?", token):
        lat, lon = (float(p) for p in re.split(r"[,，]", token))
        return {"name": f"{lat:.3f}_{lon:.3f}", "lat": lat, "lon": lon,
                "elev": None, "admin": "", "country": ""}
    site = geocode(token, lang)
    if not site:
        raise ValueError(
            f"geocoding found nothing for {token!r}; pass coordinates explicitly "
            f"as {token}@40.81,111.65"
        )
    return site


def read_sites_csv(path: str) -> list[dict]:
    """Read a site table with name / lat / lon / elevation columns (several aliases)."""
    sites = []
    with open(path, encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            def pick(*keys):
                for key in keys:
                    value = row.get(key)
                    if value is not None and str(value).strip():
                        return str(value).strip()
                return None

            name = pick("name_cn", "中文名", "name", "城市", "站点")
            lat = pick("lat", "latitude", "纬度")
            lon = pick("lon", "longitude", "经度")
            alt = pick("alt_m", "alt", "elevation", "海拔", "海拔(m)")
            if not (name and lat and lon):
                log(f"    skipping incomplete row: {row}")
                continue
            sites.append({"name": name, "lat": float(lat), "lon": float(lon),
                          "elev": float(alt) if alt else None, "admin": "", "country": ""})
    return sites


NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def split_tokens(text: str) -> list[str]:
    """Split a comma-separated site list without breaking coordinate syntax.

    ``name@lat,lon[,elev]`` keeps up to three trailing numbers, and a bare
    ``lat,lon`` pair is rejoined into one token, so ``--cities "40.81,111.65,40.65,109.84"``
    means two sites rather than four broken ones.
    """
    parts = [p.strip() for p in re.split(r"[,，]", text) if p.strip()]
    tokens: list[str] = []
    index = 0
    while index < len(parts):
        part = parts[index]
        if "@" in part:
            index += 1
            coords: list[str] = []
            while index < len(parts) and len(coords) < 3 and NUMBER.fullmatch(parts[index]):
                coords.append(parts[index])
                index += 1
            tokens.append(part + ("," + ",".join(coords) if coords else ""))
            continue
        if (NUMBER.fullmatch(part) and index + 1 < len(parts)
                and NUMBER.fullmatch(parts[index + 1])):
            tokens.append(part + "," + parts[index + 1])
            index += 2
            continue
        tokens.append(part)
        index += 1
    return tokens


def split_years(y0: int, y1: int, chunk: int = 5):
    year = y0
    while year <= y1:
        year_end = min(year + chunk - 1, y1)
        yield year, year_end
        year = year_end + 1


def fetch_city(site: dict, start: str, end: str, model: str, timezone: str, pause: float) -> dict:
    """Download the daily series for one site; returns {date: {col: value}}."""
    rows: dict[str, dict] = {}
    first_year, last_year = int(start[:4]), int(end[:4])
    for year, year_end in split_years(first_year, last_year):
        a = start if year == first_year else f"{year}-01-01"
        b = end if year_end == last_year else f"{year_end}-12-31"
        qs = {
            "latitude": site["lat"],
            "longitude": site["lon"],
            "start_date": a,
            "end_date": b,
            "daily": ",".join(DAILY_VARS),
            "models": model,
            "timezone": timezone,
        }
        data = http_json(ARCHIVE + "?" + urllib.parse.urlencode(qs, safe=",:"))

        # Open-Meteo silently omits variables it cannot serve; fill them with None
        # instead of raising KeyError, so one gap cannot abort a whole run.
        daily = data.get("daily") or {}
        missing = [var for var in DAILY_VARS if var not in daily]
        if missing:
            log(f"    warning: API returned no column for {missing}; filled with null")
        days = daily.get("time", [])
        for i, day in enumerate(days):
            rows[day] = {
                DAILY_VARS[var]: (daily[var][i] if var in daily and i < len(daily[var]) else None)
                for var in DAILY_VARS
            }
        log(f"    {a} ~ {b}: {len(days)} days")
        if pause:
            time.sleep(pause)

    gaps = [day for day, values in rows.items() if any(v is None for v in values.values())]
    if gaps:
        log(f"    warning: {len(gaps)} day(s) contain null values, e.g. {gaps[:3]}")
    return rows


def _mean(values) -> float | None:
    vals = [v for v in values if v is not None]
    return sum(vals) / len(vals) if vals else None


def _round(value, digits: int):
    return None if value is None else round(value, digits)


def monthly_table(rows: dict) -> list[dict]:
    """Aggregate daily rows into calendar-month rows."""
    buckets: dict[tuple[int, int], list[dict]] = {}
    for day in sorted(rows):
        year, month = int(day[:4]), int(day[5:7])
        buckets.setdefault((year, month), []).append(rows[day])

    out = []
    for (year, month), values in sorted(buckets.items()):
        rain_total = sum(v["precip_mm"] for v in values if v["precip_mm"] is not None)
        et0_total = sum(v["et0_mm"] for v in values if v["et0_mm"] is not None)
        wind = _mean([v["wind_kmh"] for v in values])
        sunshine = _mean([v["sunshine_s"] for v in values])
        out.append({
            "year": year,
            "month": month,
            "days": len(values),
            "tmax": _round(_mean([v["tmax"] for v in values]), 2),
            "tmin": _round(_mean([v["tmin"] for v in values]), 2),
            "rh": _round(_mean([v["rh_mean"] for v in values]), 1),
            "wind_kmd": _round(wind * 24 if wind is not None else None, 1),
            "sun_h": _round(sunshine / 3600 if sunshine is not None else None, 2),
            "rain_mm": _round(rain_total, 1),
            "et0_mm": _round(et0_total, 1),
        })
    return out


def normals(monthly: list[dict]) -> list[dict]:
    """Average calendar-month rows across years into 12 CROPWAT rows."""
    out = []
    for month in range(1, 13):
        subset = [r for r in monthly if r["month"] == month]
        if not subset:
            continue
        out.append({
            "month": month,
            "tmax": _round(_mean([r["tmax"] for r in subset]), 2),
            "tmin": _round(_mean([r["tmin"] for r in subset]), 2),
            "rh": _round(_mean([r["rh"] for r in subset]), 2),
            "wind_kmd": _round(_mean([r["wind_kmd"] for r in subset]), 2),
            "sun_h": _round(_mean([r["sun_h"] for r in subset]), 2),
            "rain_mm": _round(_mean([r["rain_mm"] for r in subset]), 2),
            "et0_mm": _round(_mean([r["et0_mm"] for r in subset]), 2),
            "years": len(subset),
        })
    return out


def slug(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "_", name).strip("_") or "site"


def write_csv(path: str, fieldnames: list[str], rows: list[dict]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="fetch_weather.py",
        description="Fetch Open-Meteo historical weather and build CROPWAT climate tables.",
    )
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--cities", default="",
                    help="comma-separated city names; use 'name@lat,lon[,elev]' to override geocoding")
    ap.add_argument("--sites", default="", help="CSV with name/name_cn, lat, lon and optional elevation columns")
    ap.add_argument("--start", default="1991-01-01", help="first day (inclusive), default 1991-01-01")
    ap.add_argument("--end", default="2020-12-31", help="last day (inclusive), default 2020-12-31")
    ap.add_argument("--years", type=int, default=0,
                    help="use the last N complete calendar years instead of --start/--end")
    ap.add_argument("--model", default="best_match",
                    help="best_match (widest coverage, default) or era5 (single consistent source)")
    ap.add_argument("--timezone", default="auto",
                    help="timezone for daily aggregation; 'auto' uses the site's local time (default)")
    ap.add_argument("--geocode-lang", default="zh", help="geocoding result language, default zh")
    ap.add_argument("--out", default="cropwat_weather", help="output directory")
    ap.add_argument("--pause", type=float, default=5.0, help="seconds between chunk requests")
    ap.add_argument("--dry-run", action="store_true", help="resolve sites and estimate quota only")
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.years:
        end_year = date.today().year - 1
        start_year = end_year - args.years + 1
        args.start, args.end = f"{start_year}-01-01", f"{end_year}-12-31"

    sites: list[dict] = []
    for token in split_tokens(args.cities) if args.cities else []:
        try:
            site = parse_site(token, args.geocode_lang)
        except (ValueError, RuntimeError) as exc:
            raise SystemExit(f"cannot resolve {token!r}: {exc}") from exc
        if site:
            sites.append(site)
    if args.sites:
        sites += read_sites_csv(args.sites)
    if not sites:
        raise SystemExit("no sites: pass --cities and/or --sites")

    years = int(args.end[:4]) - int(args.start[:4]) + 1
    log(f"{len(sites)} site(s), {args.start} ~ {args.end}, model={args.model}, timezone={args.timezone}")
    log(f"estimated quota cost ~{len(sites) * years * CALLS_PER_SITE_YEAR} calls "
        f"(free tier: 10,000/day, 600/minute; the script paces itself)")

    if args.dry_run:
        for site in sites:
            log(f"  {site['name']}: {site['lat']:.4f}, {site['lon']:.4f}, elev={site['elev']} {site['admin']}")
        return 0

    os.makedirs(args.out, exist_ok=True)
    combined: list[dict] = []
    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "tool": f"openmeteo-cropwat {__version__}",
        "source": "Open-Meteo Historical Weather API (archive-api.open-meteo.com)",
        "model": args.model,
        "timezone": args.timezone,
        "start": args.start,
        "end": args.end,
        "sites": [],
    }

    failures = []
    for index, site in enumerate(sites, 1):
        log(f"[{index}/{len(sites)}] {site['name']}")
        try:
            rows = fetch_city(site, args.start, args.end, args.model, args.timezone, args.pause)
        except (RuntimeError, KeyError, ValueError) as exc:
            log(f"    failed: {exc}")
            failures.append({"name": site["name"], "error": str(exc)})
            continue
        if not rows:
            log("    no data returned, skipped")
            failures.append({"name": site["name"], "error": "empty response"})
            continue

        monthly = monthly_table(rows)
        norm = normals(monthly)
        base = slug(site["name"])

        daily_rows = [{
            "date": day,
            "tmax": v["tmax"],
            "tmin": v["tmin"],
            "rh": v["rh_mean"],
            "wind_kmh": v["wind_kmh"],
            "rad_mj": v["rad_mj"],
            "sun_h": _round(v["sunshine_s"] / 3600 if v["sunshine_s"] is not None else None, 2),
            "rain_mm": v["precip_mm"],
            "et0_mm": v["et0_mm"],
        } for day, v in sorted(rows.items())]

        write_csv(os.path.join(args.out, "daily", f"{base}.csv"),
                  ["date", "tmax", "tmin", "rh", "wind_kmh", "rad_mj", "sun_h", "rain_mm", "et0_mm"],
                  daily_rows)
        write_csv(os.path.join(args.out, "monthly", f"{base}.csv"),
                  ["year", "month", "days", "tmax", "tmin", "rh", "wind_kmd", "sun_h", "rain_mm", "et0_mm"],
                  monthly)
        write_csv(os.path.join(args.out, "cropwat", f"{base}.csv"),
                  ["month", "tmax", "tmin", "rh", "wind_kmd", "sun_h", "rain_mm", "et0_mm", "years"],
                  norm)

        if len(norm) < 12:
            log(f"    warning: only {len(norm)}/12 months available for this period")

        for row in norm:
            combined.append({
                "name": site["name"],
                "lat": round(site["lat"], 4),
                "lon": round(site["lon"], 4),
                "elev": site["elev"],
                **row,
            })
        manifest["sites"].append({
            "name": site["name"],
            "lat": site["lat"],
            "lon": site["lon"],
            "elev": site["elev"],
            "days": len(rows),
            "first": min(rows),
            "last": max(rows),
        })
        log(f"    done: {len(rows)} days, {len(monthly)} months, {len(norm)} normal rows")

    if combined:
        write_csv(os.path.join(args.out, "cropwat_all.csv"),
                  ["name", "lat", "lon", "elev", "month", "tmax", "tmin", "rh",
                   "wind_kmd", "sun_h", "rain_mm", "et0_mm", "years"],
                  combined)
    if failures:
        manifest["failures"] = failures
    with open(os.path.join(args.out, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)

    log(f"finished: {STATE['requests']} request(s), quota cost {STATE['cost']:.0f}; "
        f"output at {os.path.abspath(args.out)}")
    if failures:
        log(f"warning: {len(failures)} site(s) failed, see manifest.json")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
