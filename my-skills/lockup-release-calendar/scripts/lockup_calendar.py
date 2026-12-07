#!/usr/bin/env python3
"""Build a lockup-release calendar and audit historical unlock event windows.

Reads two local CSV snapshots: upcoming/historical restricted-share unlock events
and daily closes for the affected codes plus a benchmark. It ranks the next
``--horizon-days`` unlocks by unlock value as a share of float market value, then
measures the stock's return from ``--pre-days`` trading rows before the first
session on/after the release date to ``--post-days`` rows after it, net of the
benchmark over the same dates. No network access, no forecast, no trade advice.
"""
import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys

SCHEMA_VERSION = 1
EVENT_COLUMNS = ("code", "name", "release_date", "unlock_shares", "float_shares", "price_date", "close_price")
PRICE_COLUMNS = ("date", "code", "close")
DEFAULT_HORIZON_DAYS = 90
DEFAULT_PRE_DAYS = 5
DEFAULT_POST_DAYS = 20
DEFAULT_BENCHMARK = "BENCHMARK"
DATE_FORMAT = "%Y-%m-%d"
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
CODE_PATTERN = re.compile(r"[0-9]{6}")
SCOPE = ("Offline lockup-release calendar and event-window audit on user-supplied unlock events and daily closes: "
         "future unlock value versus float market value, and T-pre/T+post excess returns around historical releases; "
         "no fetching, no forecasting and no trade advice.")
LIMITATIONS = [
    "Unlock dates, share counts, float shares and prices are user inputs, not exchange announcements or audited filings",
    "The calendar is a price-snapshot screen, not a selling-pressure forecast: unlock value is not the amount that will be sold",
    "Float shares and prices come from the input file; no free-float adjustment, corporate-action adjustment or share-count revision is modeled",
    "Event windows use trading rows present in the supplied price file, not an exchange calendar; missing or suspended sessions are not filled",
    "Returns are close-to-close price returns without dividends, transaction costs, market impact or intraday timing",
    "Only the supplied codes appear, so delisted, suspended or non-covered names are absent; medians and win rates are subject to survivorship bias",
    "Not a forecast, signal, valuation or endorsement; the sample period and benchmark must be read with every summary",
]
FORWARD = "calendar"
HISTORICAL = "history"


def _text(value):
    if value is None:
        return ""
    return value.strip() if isinstance(value, str) else str(value).strip()


def _parse_date(value, label):
    text = _text(value)
    if not text:
        raise ValueError(f"{label} is required")
    if not DATE_PATTERN.fullmatch(text):
        raise ValueError(f"{label} must be a calendar date in YYYY-MM-DD form, got {text!r}")
    try:
        return datetime.strptime(text, DATE_FORMAT).date()
    except ValueError as exc:
        raise ValueError(f"{label} must be a calendar date in YYYY-MM-DD form, got {text!r}") from exc


def _parse_positive(value, label):
    text = _text(value)
    if not text:
        raise ValueError(f"{label} is required")
    try:
        number = float(text)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be numeric, got {text!r}") from exc
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{label} must be a positive finite number, got {text!r}")
    return number


def _read_csv(path, required, label):
    raw = Path(path).read_bytes()
    if not raw:
        raise ValueError(f"{label} CSV is empty: {path}")
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames is None:
        raise ValueError(f"{label} CSV has no header: {path}")
    header = {_text(name).lower(): name for name in reader.fieldnames if name is not None}
    missing = [name for name in required if name.lower() not in header]
    if missing:
        raise ValueError(f"{label} CSV is missing required column(s): {', '.join(missing)}")
    rows = []
    for line_number, row in enumerate(reader, start=2):
        if row is None:
            continue
        values = {key: _text(row.get(original)) for key, original in header.items()}
        if all(value == "" for value in values.values()):
            continue
        values["__line__"] = line_number
        rows.append(values)
    if not rows:
        raise ValueError(f"{label} CSV contains no data rows: {path}")
    return raw, rows


def _load_events(path, as_of):
    raw, rows = _read_csv(path, EVENT_COLUMNS, "event")
    events = []
    seen = {}
    for row in rows:
        line = row["__line__"]
        code = row.get("code", "")
        if not CODE_PATTERN.fullmatch(code):
            raise ValueError(f"event row {line}: code must be six ASCII digits, got {code!r}")
        name = row.get("name", "")
        if not name:
            raise ValueError(f"event row {line}: name is required")
        release = _parse_date(row.get("release_date"), f"event row {line}: release_date")
        price_date = _parse_date(row.get("price_date"), f"event row {line}: price_date")
        if price_date > as_of:
            raise ValueError(f"event row {line}: price_date {price_date.isoformat()} is after as_of {as_of.isoformat()}")
        key = (code, release)
        if key in seen:
            raise ValueError(f"event row {line}: duplicate code/release_date {code}/{release.isoformat()}")
        seen[key] = line
        events.append({
            "code": code,
            "name": name,
            "release_date": release,
            "unlock_shares": _parse_positive(row.get("unlock_shares"), f"event row {line}: unlock_shares"),
            "float_shares": _parse_positive(row.get("float_shares"), f"event row {line}: float_shares"),
            "price_date": price_date,
            "close_price": _parse_positive(row.get("close_price"), f"event row {line}: close_price"),
        })
    return raw, events


def _load_prices(path, benchmark):
    raw, rows = _read_csv(path, PRICE_COLUMNS, "price")
    series = {}
    seen = set()
    for row in rows:
        line = row["__line__"]
        code = row.get("code", "")
        if code != benchmark and not CODE_PATTERN.fullmatch(code):
            raise ValueError(f"price row {line}: code must be six ASCII digits or {benchmark!r}, got {code!r}")
        day = _parse_date(row.get("date"), f"price row {line}: date")
        close = _parse_positive(row.get("close"), f"price row {line}: close")
        key = (code, day)
        if key in seen:
            raise ValueError(f"price row {line}: duplicate code/date {code}/{day.isoformat()}")
        seen.add(key)
        series.setdefault(code, []).append((day, close))
    for code in series:
        series[code].sort(key=lambda item: item[0])
    if benchmark not in series:
        raise ValueError(f"price CSV must contain benchmark code {benchmark!r}")
    return raw, series


def _calendar(events, as_of, horizon_days):
    entries = []
    for event in events:
        days_until = (event["release_date"] - as_of).days
        if not 0 < days_until <= horizon_days:
            continue
        unlock_value = event["unlock_shares"] * event["close_price"]
        float_market_cap = event["float_shares"] * event["close_price"]
        entries.append({
            "code": event["code"],
            "name": event["name"],
            "release_date": event["release_date"].isoformat(),
            "days_until": days_until,
            "unlock_shares": event["unlock_shares"],
            "float_shares": event["float_shares"],
            "price_date": event["price_date"].isoformat(),
            "close_price": event["close_price"],
            "unlock_value": round(unlock_value, 2),
            "float_market_cap": round(float_market_cap, 2),
            "unlock_ratio_pct": round(event["unlock_shares"] / event["float_shares"] * 100, 6),
        })
    entries.sort(key=lambda entry: (-(entry["unlock_shares"] / entry["float_shares"]),
                                    entry["code"], entry["release_date"]))
    for rank, entry in enumerate(entries, 1):
        entry["rank"] = rank
    return entries


def _event_study(events, series, as_of, pre_days, post_days, benchmark):
    records = []
    skipped = []
    benchmark_rows = {day: close for day, close in series[benchmark]}
    for event in sorted((item for item in events if item["release_date"] <= as_of),
                        key=lambda item: (item["code"], item["release_date"])):
        code = event["code"]
        rows = series.get(code)
        if not rows:
            skipped.append(_skipped(event, "no_price_rows"))
            continue
        event_index = next((index for index, (day, _) in enumerate(rows) if day >= event["release_date"]), None)
        if event_index is None:
            skipped.append(_skipped(event, "no_price_on_or_after_release"))
            continue
        entry_index = event_index - pre_days
        exit_index = event_index + post_days
        if entry_index < 0 or exit_index >= len(rows):
            skipped.append(_skipped(event, "insufficient_price_window"))
            continue
        entry_day, entry_close = rows[entry_index]
        exit_day, exit_close = rows[exit_index]
        if entry_day > as_of or exit_day > as_of:
            skipped.append(_skipped(event, "window_extends_past_as_of"))
            continue
        if entry_day not in benchmark_rows or exit_day not in benchmark_rows:
            skipped.append(_skipped(event, "benchmark_window_missing"))
            continue
        stock_return = exit_close / entry_close - 1
        benchmark_return = benchmark_rows[exit_day] / benchmark_rows[entry_day] - 1
        excess_return = stock_return - benchmark_return
        records.append({
            "code": code,
            "name": event["name"],
            "release_date": event["release_date"].isoformat(),
            "event_date": rows[event_index][0].isoformat(),
            "entry_date": entry_day.isoformat(),
            "exit_date": exit_day.isoformat(),
            "entry_close": entry_close,
            "exit_close": exit_close,
            "stock_return_pct": round(stock_return * 100, 6),
            "benchmark_return_pct": round(benchmark_return * 100, 6),
            "excess_return_pct": round(excess_return * 100, 6),
        })
    excess = [record["excess_return_pct"] for record in records]
    wins = sum(1 for value in excess if value > 0)
    return {
        "events": records,
        "skipped": skipped,
        "summary": {
            "historical_events": sum(1 for event in events if event["release_date"] <= as_of),
            "evaluated_events": len(records),
            "skipped_events": len(skipped),
            "wins": wins,
            "win_rate_pct": round(wins / len(records) * 100, 6) if records else None,
            "median_excess_return_pct": round(statistics.median(excess), 6) if excess else None,
            "mean_excess_return_pct": round(statistics.fmean(excess), 6) if excess else None,
            "sample_start": min(record["entry_date"] for record in records) if records else None,
            "sample_end": max(record["exit_date"] for record in records) if records else None,
            "window": {"pre_days": pre_days, "post_days": post_days},
            "benchmark": benchmark,
        },
    }


def _skipped(event, reason):
    return {"code": event["code"], "name": event["name"],
            "release_date": event["release_date"].isoformat(), "reason": reason}


def _sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def _write_output(payload, out_path):
    target = Path(out_path)
    if target.exists():
        raise ValueError(f"refusing to overwrite existing output file: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def run(events_path, prices_path, as_of_text, out_path, horizon_days, pre_days, post_days, benchmark):
    if horizon_days <= 0:
        raise ValueError("--horizon-days must be a positive integer")
    if pre_days < 0 or post_days < 0 or pre_days + post_days == 0:
        raise ValueError("--pre-days and --post-days must be non-negative and not both zero")
    as_of = _parse_date(as_of_text, "--as-of")
    event_raw, events = _load_events(events_path, as_of)
    price_raw, series = _load_prices(prices_path, benchmark)
    calendar = _calendar(events, as_of, horizon_days)
    study = _event_study(events, series, as_of, pre_days, post_days, benchmark)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "parameters": {
            "as_of": as_of.isoformat(),
            "horizon_days": horizon_days,
            "pre_days": pre_days,
            "post_days": post_days,
            "benchmark": benchmark,
            "events_file": str(events_path),
            "prices_file": str(prices_path),
        },
        "source_sha256": {
            "events": _sha256(event_raw),
            "prices": _sha256(price_raw),
        },
        "calendar": calendar,
        "calendar_summary": {
            "events_total": len(events),
            "future_events": len(calendar),
            "horizon_end": (as_of + timedelta(days=horizon_days)).isoformat(),
            "max_unlock_ratio_pct": max((entry["unlock_ratio_pct"] for entry in calendar), default=None),
            "top_code": calendar[0]["code"] if calendar else None,
        },
        "event_study": study,
        "scope": SCOPE,
        "limitations": LIMITATIONS,
    }
    _write_output(payload, out_path)
    summary = study["summary"]
    print(f"lockup calendar as of {as_of.isoformat()}: future={len(calendar)} "
          f"evaluated={summary['evaluated_events']} win_rate={summary['win_rate_pct']}% "
          f"median_excess={summary['median_excess_return_pct']}pp -> {out_path}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", required=True, help="CSV with code,name,release_date,unlock_shares,float_shares,price_date,close_price")
    parser.add_argument("--prices", required=True, help="CSV with date,code,close; include the benchmark code")
    parser.add_argument("--as-of", required=True, dest="as_of", help="calendar date in YYYY-MM-DD form")
    parser.add_argument("--out", required=True, help="JSON output path; existing files are not overwritten")
    parser.add_argument("--horizon-days", type=int, default=DEFAULT_HORIZON_DAYS, dest="horizon_days",
                        help=f"forward calendar window in calendar days (default {DEFAULT_HORIZON_DAYS})")
    parser.add_argument("--pre-days", type=int, default=DEFAULT_PRE_DAYS, dest="pre_days",
                        help=f"trading rows before the event session (default {DEFAULT_PRE_DAYS})")
    parser.add_argument("--post-days", type=int, default=DEFAULT_POST_DAYS, dest="post_days",
                        help=f"trading rows after the event session (default {DEFAULT_POST_DAYS})")
    parser.add_argument("--benchmark", default=DEFAULT_BENCHMARK,
                        help=f"benchmark code in the price CSV (default {DEFAULT_BENCHMARK})")
    args = parser.parse_args(argv)
    try:
        return run(args.events, args.prices, args.as_of, args.out, args.horizon_days,
                   args.pre_days, args.post_days, args.benchmark)
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
