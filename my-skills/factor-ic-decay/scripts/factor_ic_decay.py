#!/usr/bin/env python3
"""Rank-IC decay diagnostics for a local factor panel.

Reads a long factor CSV (date, code, factor_value) and a long price CSV
(date, code, close), computes the monthly cross-sectional rank IC between the
factor and the next period's return, summarises IC mean / ICIR / Newey-West t,
builds five factor-ranked layers with annualised returns and monotonicity, and
reports top-layer turnover plus the IC autocorrelation half-life. No network
access, no forecast, no trade advice.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

SCHEMA_VERSION = 1
QUANTILES = 5
MIN_NAMES = 10
DEFAULT_PERIODS_PER_YEAR = 12
DEFAULT_NW_LAG = 3
DATE_FORMAT = "%Y-%m-%d"
SCOPE = ("Offline factor panel diagnostics on user-supplied factor values and closes: "
         "cross-sectional rank IC, five factor-ranked layers, turnover and IC decay; "
         "no fetching, no forecasting and no trade advice.")
LIMITATIONS = [
    "Factor values, dates and closes are user inputs, not an audited factor library or an exchange calendar",
    "Rank IC is a cross-sectional Spearman correlation per rebalance pair; it is not a causal effect or a tradable alpha estimate",
    "Layers are equal-weight, long-only and rebalanced at the supplied dates; shorting, costs, capacity and market impact are not modeled",
    "Annualisation compounds the mean period return at --periods-per-year; it is a descriptive conversion, not a forecast",
    "Turnover is measured on the top layer only and assumes names can be traded at the close on each rebalance date",
    "The IC half-life is an AR(1) statistic on the supplied IC series; short or non-stationary samples can make it unstable or undefined",
    "Only the supplied codes appear, so delisted, suspended or non-covered names are absent; results carry survivorship bias",
    "Not a forecast, signal, valuation or endorsement; the sample period, factor definition and layer construction must be read with every number",
]


def _text(value):
    if value is None:
        return ""
    return value.strip() if isinstance(value, str) else str(value).strip()


def _parse_date(value, label):
    text = _text(value)
    if not text:
        raise ValueError(f"{label} is required")
    try:
        return datetime.strptime(text, DATE_FORMAT).date()
    except ValueError as exc:
        raise ValueError(f"{label} must be a calendar date in YYYY-MM-DD form, got {text!r}") from exc


def _parse_float(value, label):
    text = _text(value)
    if not text:
        raise ValueError(f"{label} is required")
    try:
        number = float(text)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be numeric, got {text!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} must be finite, got {text!r}")
    return number


def _read_csv(path, required, label):
    raw = Path(path).read_bytes()
    if not raw:
        raise ValueError(f"{label} CSV is empty: {path}")
    reader = csv.DictReader(raw.decode("utf-8-sig").splitlines())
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


def _average_ranks(values):
    count = len(values)
    order = sorted(range(count), key=lambda index: values[index])
    ranks = [0.0] * count
    start = 0
    while start < count:
        end = start
        while end + 1 < count and values[order[end + 1]] == values[order[start]]:
            end += 1
        average = (start + end) / 2.0 + 1.0
        for position in range(start, end + 1):
            ranks[order[position]] = average
        start = end + 1
    return ranks


def _spearman(left, right):
    if len(left) < 2:
        return None
    left_ranks = _average_ranks(left)
    right_ranks = _average_ranks(right)
    count = len(left)
    mean_left = sum(left_ranks) / count
    mean_right = sum(right_ranks) / count
    covariance = sum((a - mean_left) * (b - mean_right) for a, b in zip(left_ranks, right_ranks))
    variance_left = sum((a - mean_left) ** 2 for a in left_ranks)
    variance_right = sum((b - mean_right) ** 2 for b in right_ranks)
    if variance_left == 0 or variance_right == 0:
        return None
    return covariance / math.sqrt(variance_left * variance_right)


def _load_factors(path):
    raw, rows = _read_csv(path, ("date", "code", "factor_value"), "factor")
    factors = []
    seen = set()
    for row in rows:
        line = row["__line__"]
        day = _parse_date(row.get("date"), f"factor row {line}: date")
        code = row.get("code", "")
        if not code:
            raise ValueError(f"factor row {line}: code is required")
        key = (day, code)
        if key in seen:
            raise ValueError(f"factor row {line}: duplicate date/code {day.isoformat()}/{code}")
        seen.add(key)
        factors.append({"date": day, "code": code,
                        "value": _parse_float(row.get("factor_value"), f"factor row {line}: factor_value")})
    dates = sorted({item["date"] for item in factors})
    if len(dates) < 2:
        raise ValueError("factor CSV must contain at least two rebalance dates")
    return raw, factors, dates


def _load_prices(path):
    raw, rows = _read_csv(path, ("date", "code", "close"), "price")
    prices = {}
    for row in rows:
        line = row["__line__"]
        day = _parse_date(row.get("date"), f"price row {line}: date")
        code = row.get("code", "")
        if not code:
            raise ValueError(f"price row {line}: code is required")
        close = _parse_float(row.get("close"), f"price row {line}: close")
        if close <= 0:
            raise ValueError(f"price row {line}: close must be positive, got {close!r}")
        key = (day, code)
        if key in prices:
            raise ValueError(f"price row {line}: duplicate date/code {day.isoformat()}/{code}")
        prices[key] = close
    return raw, prices


def _newey_west(series, lag):
    count = len(series)
    mean = sum(series) / count
    gamma0 = sum((value - mean) ** 2 for value in series) / count
    variance = gamma0
    for offset in range(1, min(lag, count - 1) + 1):
        gamma = sum((series[index] - mean) * (series[index - offset] - mean)
                    for index in range(offset, count)) / count
        variance += 2 * (1 - offset / (lag + 1)) * gamma
    standard_error = math.sqrt(max(variance, 0.0) / count)
    if standard_error == 0:
        return None, standard_error
    return mean / standard_error, standard_error


def _half_life(series):
    count = len(series)
    if count < 3:
        return None, None
    mean = sum(series) / count
    denominator = sum((value - mean) ** 2 for value in series)
    if denominator == 0:
        return None, None
    numerator = sum((series[index] - mean) * (series[index - 1] - mean) for index in range(1, count))
    rho = numerator / denominator
    if not 0 < rho < 1:
        return rho, None
    return rho, math.log(0.5) / math.log(rho)


def _annualised(mean_return, periods_per_year):
    base = 1 + mean_return
    if base <= 0:
        return None
    return base ** periods_per_year - 1


def run(factors_path, prices_path, out_path, ic_csv_path, periods_per_year, nw_lag):
    if periods_per_year <= 0:
        raise ValueError("--periods-per-year must be a positive integer")
    if nw_lag < 0:
        raise ValueError("--nw-lag must be a non-negative integer")
    if Path(out_path).resolve() == Path(ic_csv_path).resolve():
        raise ValueError("--out and --ic-csv must be different paths")
    for target in (Path(out_path), Path(ic_csv_path)):
        if target.exists():
            raise ValueError(f"refusing to overwrite existing output file: {target}")

    factor_raw, factors, dates = _load_factors(factors_path)
    price_raw, prices = _load_prices(prices_path)
    by_date = {}
    for item in factors:
        by_date.setdefault(item["date"], []).append(item)

    periods = []
    skipped = []
    dropped = 0
    for index in range(len(dates) - 1):
        current, forward = dates[index], dates[index + 1]
        rows = by_date.get(current, [])
        usable = []
        for row in rows:
            start_price = prices.get((current, row["code"]))
            end_price = prices.get((forward, row["code"]))
            if start_price is None or end_price is None:
                dropped += 1
                continue
            usable.append({"code": row["code"], "factor": row["value"],
                           "return": end_price / start_price - 1})
        if len(usable) < MIN_NAMES:
            skipped.append({"date": current.isoformat(), "reason": "too_few_names",
                            "observations": len(usable)})
            continue
        usable.sort(key=lambda item: (item["factor"], item["code"]))
        rank_ic = _spearman([item["factor"] for item in usable],
                            [item["return"] for item in usable])
        if rank_ic is None:
            skipped.append({"date": current.isoformat(), "reason": "degenerate_ic",
                            "observations": len(usable)})
            continue
        layer_members = [[] for _ in range(QUANTILES)]
        layer_returns = [[] for _ in range(QUANTILES)]
        for position, item in enumerate(usable):
            layer = min(QUANTILES - 1, position * QUANTILES // len(usable))
            layer_members[layer].append(item["code"])
            layer_returns[layer].append(item["return"])
        layer_means = [sum(values) / len(values) for values in layer_returns]
        periods.append({
            "date": current.isoformat(),
            "forward_end": forward.isoformat(),
            "observations": len(usable),
            "rank_ic": round(rank_ic, 9),
            "layer_returns_pct": [round(value * 100, 6) for value in layer_means],
            "top_layer_codes": layer_members[-1],
        })

    if not periods:
        raise ValueError("no period has enough names to build five layers")

    ics = [period["rank_ic"] for period in periods]
    effective_lag = min(nw_lag, len(ics) - 1)
    ic_mean = statistics.fmean(ics)
    ic_std = statistics.stdev(ics) if len(ics) > 1 else None
    icir = ic_mean / ic_std if ic_std else None
    nw_t, nw_se = _newey_west(ics, effective_lag) if len(ics) > 1 else (None, None)
    rho, half_life = _half_life(ics)

    layer_mean_returns = []
    for layer in range(QUANTILES):
        values = [period["layer_returns_pct"][layer] / 100 for period in periods]
        layer_mean_returns.append(statistics.fmean(values))
    layer_annualised = [_annualised(value, periods_per_year) for value in layer_mean_returns]
    monotonicity = (_spearman(list(range(QUANTILES)), layer_annualised)
                    if all(value is not None for value in layer_annualised) else None)
    top_minus_bottom = (layer_annualised[-1] - layer_annualised[0]
                        if layer_annualised[-1] is not None and layer_annualised[0] is not None else None)

    turnovers = []
    for previous, current in zip(periods, periods[1:]):
        if previous["forward_end"] != current["date"]:
            continue
        previous_codes = set(previous["top_layer_codes"])
        current_codes = set(current["top_layer_codes"])
        if previous_codes:
            turnovers.append(1 - len(previous_codes & current_codes) / len(previous_codes))
    turnover_average = statistics.fmean(turnovers) if turnovers else None

    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "parameters": {
            "factors_file": str(factors_path),
            "prices_file": str(prices_path),
            "periods_per_year": periods_per_year,
            "nw_lag": nw_lag,
            "quantiles": QUANTILES,
            "min_names": MIN_NAMES,
        },
        "source_sha256": {
            "factors": hashlib.sha256(factor_raw).hexdigest(),
            "prices": hashlib.sha256(price_raw).hexdigest(),
        },
        "periods": periods,
        "ic_summary": {
            "observations": len(ics),
            "mean": round(ic_mean, 9),
            "std": round(ic_std, 9) if ic_std is not None else None,
            "icir": round(icir, 9) if icir is not None else None,
            "newey_west_lag": effective_lag,
            "newey_west_lag_requested": nw_lag,
            "newey_west_t": round(nw_t, 9) if nw_t is not None else None,
            "newey_west_se": round(nw_se, 9) if nw_se is not None else None,
            "positive_ratio": round(sum(1 for value in ics if value > 0) / len(ics), 9),
        },
        "layer_summary": [
            {"layer": layer,
             "mean_period_return_pct": round(layer_mean_returns[layer] * 100, 6),
             "annualized_return_pct": round(layer_annualised[layer] * 100, 6)
             if layer_annualised[layer] is not None else None}
            for layer in range(QUANTILES)
        ],
        "layer_monotonicity": round(monotonicity, 9) if monotonicity is not None else None,
        "top_minus_bottom_annualized_pct": round(top_minus_bottom * 100, 6)
        if top_minus_bottom is not None else None,
        "turnover": {
            "top_layer_average": round(turnover_average, 9) if turnover_average is not None else None,
            "transitions": len(turnovers),
        },
        "half_life": {
            "ic_autocorrelation": round(rho, 9) if rho is not None else None,
            "periods": round(half_life, 9) if half_life is not None else None,
        },
        "skipped_periods": skipped,
        "dropped_observations": dropped,
        "sample": {"start": dates[0].isoformat(), "end": dates[-1].isoformat()},
        "scope": SCOPE,
        "limitations": LIMITATIONS,
    }

    csv_lines = ["date,forward_end,observations,rank_ic"]
    csv_lines += [f"{period['date']},{period['forward_end']},{period['observations']},{period['rank_ic']}"
                  for period in periods]
    _write_outputs(payload, Path(out_path), "\n".join(csv_lines) + "\n", Path(ic_csv_path))
    print(f"factor IC decay: periods={len(periods)} ic_mean={payload['ic_summary']['mean']} "
          f"icir={payload['ic_summary']['icir']} nw_t={payload['ic_summary']['newey_west_t']} -> {out_path}")
    return 0


def _write_outputs(payload, json_path, csv_text, csv_path):
    written = []
    try:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_text(csv_text, encoding="utf-8", newline="\n")
        written.append(csv_path)
        json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8", newline="\n")
        written.append(json_path)
    except OSError:
        for path in written:
            path.unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factors", required=True, help="CSV with date,code,factor_value")
    parser.add_argument("--prices", required=True, help="CSV with date,code,close")
    parser.add_argument("--out", required=True, help="JSON output path; existing files are not overwritten")
    parser.add_argument("--ic-csv", required=True, dest="ic_csv", help="monthly IC CSV path; existing files are not overwritten")
    parser.add_argument("--periods-per-year", type=int, default=DEFAULT_PERIODS_PER_YEAR, dest="periods_per_year",
                        help=f"annualisation periods per year (default {DEFAULT_PERIODS_PER_YEAR})")
    parser.add_argument("--nw-lag", type=int, default=DEFAULT_NW_LAG, dest="nw_lag",
                        help=f"Newey-West Bartlett lag (default {DEFAULT_NW_LAG})")
    args = parser.parse_args(argv)
    try:
        return run(args.factors, args.prices, args.out, args.ic_csv,
                   args.periods_per_year, args.nw_lag)
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
