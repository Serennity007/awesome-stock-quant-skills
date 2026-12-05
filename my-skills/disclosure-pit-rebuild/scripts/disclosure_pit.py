#!/usr/bin/env python3
"""Rebuild a point-in-time view of scheduled/actual disclosure dates and financial fields.

Reads two local CSV snapshots (scheduled disclosure dates and financial-report fields), then
reports what was visible at a chosen as-of date, how the repository's fixed 120-day reporting
lag compares with the real disclosure dates, and how many historical rows the fixed-lag
approximation would have exposed before their actual announcement. No network access, no
forecast, no trade instruction.
"""
import argparse
import csv
from datetime import date, datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics

SCHEMA_VERSION = 1
DISCLOSURE_COLUMNS = ("code", "name", "report_period", "scheduled_date", "actual_date")
FUNDAMENTAL_COLUMNS = ("code", "report_period")
DEFAULT_FIELDS = ("revenue", "net_profit")
DEFAULT_LAG_DAYS = 120
DATE_FORMAT = "%Y-%m-%d"
SCOPE = ("Offline point-in-time reconstruction on user-supplied disclosure-date and financial-report rows: "
         "visibility at an as-of date, comparison with a fixed reporting lag and a per-row field matrix; "
         "no fetching, no forecasting and no trade advice.")
LIMITATIONS = [
    "Disclosure dates and financial values are user inputs, not exchange announcements or audited statements",
    "Only the two supplied CSVs are used; no exchange holiday calendar, restatement history or delisting record is modeled",
    "A report is treated as visible from its actual disclosure date (or from the scheduled date only with "
    "--allow-scheduled-fallback); intraday timing, announcement channel and correction notices are not modeled",
    "The fixed-lag date is report_period + lag_days calendar days, matching this repository's backtest approximation; "
    "a positive gap means the approximation would show the report before its actual disclosure",
    "Historical snapshots are not rewritten; the output is a research record, not an investment-performance claim",
    "Not a forecast, signal, valuation or endorsement; the fields are whatever the user chose to expose",
]


def _text(value):
    if value is None:
        return ""
    return str(value).strip() if not isinstance(value, str) else value.strip()


def _parse_date(value, label):
    text = _text(value)
    if not text:
        raise ValueError(f"{label} is required")
    try:
        parsed = datetime.strptime(text, DATE_FORMAT).date()
    except ValueError as exc:
        raise ValueError(f"{label} must be a calendar date in YYYY-MM-DD form, got {text!r}") from exc
    return parsed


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
        values = {}
        for key, original in header.items():
            values[key] = _text(row.get(original))
        if all(value == "" for value in values.values()):
            continue
        values["__line__"] = line_number
        rows.append(values)
    if not rows:
        raise ValueError(f"{label} CSV contains no data rows: {path}")
    return raw, rows


def _load_disclosures(path):
    raw, rows = _read_csv(path, DISCLOSURE_COLUMNS, "disclosure")
    parsed = []
    seen = {}
    for row in rows:
        code = row.get("code", "")
        name = row.get("name", "")
        if not code:
            raise ValueError(f"disclosure row {row['__line__']}: code is required")
        period = _parse_date(row.get("report_period"), f"disclosure row {row['__line__']}: report_period")
        scheduled = _parse_date(row.get("scheduled_date"), f"disclosure row {row['__line__']}: scheduled_date")
        actual_text = row.get("actual_date", "")
        actual = _parse_date(actual_text, f"disclosure row {row['__line__']}: actual_date") if actual_text else None
        key = (code, period)
        if key in seen:
            raise ValueError(f"disclosure row {row['__line__']}: duplicate code/report_period {code}/{period}")
        seen[key] = row["__line__"]
        parsed.append({"code": code, "name": name, "report_period": period,
                       "scheduled_date": scheduled, "actual_date": actual})
    return raw, parsed


def _load_fundamentals(path, fields):
    required = FUNDAMENTAL_COLUMNS + tuple(fields)
    raw, rows = _read_csv(path, required, "fundamental")
    parsed = {}
    for row in rows:
        code = row.get("code", "")
        if not code:
            raise ValueError(f"fundamental row {row['__line__']}: code is required")
        period = _parse_date(row.get("report_period"), f"fundamental row {row['__line__']}: report_period")
        key = (code, period)
        if key in parsed:
            raise ValueError(f"fundamental row {row['__line__']}: duplicate code/report_period {code}/{period}")
        values = {}
        for field in fields:
            values[field] = _parse_float(row.get(field), f"fundamental row {row['__line__']}: {field}")
        parsed[key] = values
    return raw, parsed


def _build_rows(disclosures, fundamentals, as_of, lag_days, fallback):
    rows = []
    for item in sorted(disclosures, key=lambda entry: (entry["code"], entry["report_period"])):
        key = (item["code"], item["report_period"])
        if key not in fundamentals:
            raise ValueError(
                f"no financial row for {item['code']} / {item['report_period'].isoformat()}; "
                "the two inputs must describe the same code/period pairs")
        approx = item["report_period"].toordinal() + lag_days
        approx_date = date.fromordinal(approx)
        actual = item["actual_date"]
        if actual is not None and actual <= as_of:
            visible, basis = True, "actual"
        elif actual is None and fallback and item["scheduled_date"] <= as_of:
            visible, basis = True, "scheduled-fallback"
        else:
            visible, basis = False, None
        gap = (actual - approx_date).days if actual is not None else None
        if gap is None:
            pit = "unresolved"
        elif gap > 0:
            pit = "look-ahead"
        else:
            pit = "conservative"
        values = fundamentals[key] if visible else {field: None for field in fundamentals[key]}
        if visible and basis == "actual":
            status = "visible"
        elif visible and basis == "scheduled-fallback":
            status = "visible-scheduled-fallback"
        elif actual is None:
            status = "no-actual-date"
        else:
            status = "pending-disclosure"
        rows.append({
            "code": item["code"],
            "name": item["name"],
            "report_period": item["report_period"].isoformat(),
            "scheduled_date": item["scheduled_date"].isoformat(),
            "actual_disclosure_date": actual.isoformat() if actual else None,
            "fixed_lag_date": approx_date.isoformat(),
            "lag_gap_days": gap,
            "visible": visible,
            "visibility_basis": basis,
            "status": status,
            "pit_classification": pit,
            "fields": values,
        })
    return rows


def _matrix(rows, fields):
    grouped = {}
    for row in rows:
        entry = grouped.setdefault(row["code"], {"code": row["code"], "name": row["name"], "periods": []})
        entry["periods"].append({
            "report_period": row["report_period"],
            "visible": row["visible"],
            "visibility_basis": row["visibility_basis"],
            "actual_disclosure_date": row["actual_disclosure_date"],
            "fields": {field: row["fields"][field] for field in fields},
        })
    return [grouped[code] for code in sorted(grouped)]


def _summary(rows):
    gaps = [row["lag_gap_days"] for row in rows if row["lag_gap_days"] is not None]
    return {
        "total_rows": len(rows),
        "visible_rows": sum(1 for row in rows if row["visible"]),
        "pending_rows": sum(1 for row in rows if row["status"] == "pending-disclosure"),
        "unresolved_rows": sum(1 for row in rows if row["actual_disclosure_date"] is None),
        "look_ahead_violations": sum(1 for row in rows if row["pit_classification"] == "look-ahead"),
        "conservative_rows": sum(1 for row in rows if row["pit_classification"] == "conservative"),
        "median_lag_gap_days": statistics.median(gaps) if gaps else None,
        "min_lag_gap_days": min(gaps) if gaps else None,
        "max_lag_gap_days": max(gaps) if gaps else None,
        "median_abs_lag_gap_days": statistics.median([abs(gap) for gap in gaps]) if gaps else None,
        "fields_exposed": sorted({field for row in rows for field in row["fields"]}),
    }


def _sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def _write_output(payload, out_path):
    target = Path(out_path)
    if target.exists():
        raise ValueError(f"refusing to overwrite existing output file: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    target.write_text(text, encoding="utf-8", newline="\n")


def run(disclosures_path, fundamentals_path, as_of_text, out_path, lag_days, fields, fallback):
    if lag_days < 0:
        raise ValueError("--lag-days must be a non-negative integer")
    fields = [field.strip().lower() for field in fields if field.strip()]
    if not fields:
        raise ValueError("--fields must contain at least one field name")
    if len(set(fields)) != len(fields):
        raise ValueError("--fields contains duplicate names")
    for field in fields:
        if field in ("code", "report_period") or field == "__line__":
            raise ValueError(f"--fields may not reuse reserved column {field!r}")
    as_of = _parse_date(as_of_text, "--as-of")
    disclosure_raw, disclosures = _load_disclosures(disclosures_path)
    fundamental_raw, fundamentals = _load_fundamentals(fundamentals_path, fields)
    rows = _build_rows(disclosures, fundamentals, as_of, lag_days, fallback)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "parameters": {
            "as_of": as_of.isoformat(),
            "lag_days": lag_days,
            "fields": fields,
            "allow_scheduled_fallback": bool(fallback),
            "disclosure_file": str(disclosures_path),
            "fundamental_file": str(fundamentals_path),
        },
        "source_sha256": {
            "disclosures": _sha256(disclosure_raw),
            "fundamentals": _sha256(fundamental_raw),
        },
        "rows": rows,
        "matrix": _matrix(rows, fields),
        "summary": _summary(rows),
        "scope": SCOPE,
        "limitations": LIMITATIONS,
    }
    _write_output(payload, out_path)
    summary = payload["summary"]
    print(
        f"PIT view as of {as_of.isoformat()}: rows={summary['total_rows']} "
        f"visible={summary['visible_rows']} look-ahead={summary['look_ahead_violations']} "
        f"median lag gap={summary['median_lag_gap_days']} days -> {out_path}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disclosures", required=True, help="CSV with code,name,report_period,scheduled_date,actual_date")
    parser.add_argument("--fundamentals", required=True, help="CSV with code,report_period plus the chosen fields")
    parser.add_argument("--as-of", required=True, dest="as_of", help="visibility date in YYYY-MM-DD form")
    parser.add_argument("--out", required=True, help="JSON output path; existing files are not overwritten")
    parser.add_argument("--lag-days", type=int, default=DEFAULT_LAG_DAYS, dest="lag_days",
                        help=f"fixed reporting lag in calendar days (default {DEFAULT_LAG_DAYS})")
    parser.add_argument("--fields", default=",".join(DEFAULT_FIELDS),
                        help="comma-separated financial fields to expose (default revenue,net_profit)")
    parser.add_argument("--allow-scheduled-fallback", action="store_true", dest="fallback",
                        help="treat a missing actual date as visible from scheduled_date once it has passed")
    args = parser.parse_args(argv)
    try:
        return run(args.disclosures, args.fundamentals, args.as_of, args.out,
                   args.lag_days, args.fields.split(","), args.fallback)
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=__import__("sys").stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
