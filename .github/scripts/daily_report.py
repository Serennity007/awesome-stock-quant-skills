#!/usr/bin/env python3
"""Run the daily screen, expose data quality, and freeze a pending paper watchlist."""
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from paper_journal import create_journal, read_screen, verify_seal
from screen_report import render_report

CODES = "600519,000858,600036,601318,300750,000001,600900,601012,000333,600276," \
        "002415,601888,600887,603288,000651,600030,601899,002594,600585,601166"

MIN_COMPLETE_ROWS = 1
MAX_PARTIAL_SHARE = 0.5
SCHEDULE_CRON = "0 1 * * *"
SCHEDULE_UTC_HOUR = 1
GAP_LOOKBACK_DAYS = 14
MARKET_TZ = datetime.timezone(datetime.timedelta(hours=8))


def resolve_report_date(now=None, explicit=None, scheduled_cron=None):
    """Return the Beijing report date for a manual or scheduled run.

    A scheduled run is labelled by the planned UTC cron occurrence, not by the
    wall clock when GitHub finally finishes it. The daily cron fires at 01:00Z
    (09:00 Beijing), so a run delayed until 19:58Z still belongs to that same
    planned date instead of creating a hole and a duplicate on the next day.
    An explicit REPORT_DATE supports manual backfills; an unscheduled manual
    run without it keeps the previous behaviour and uses today in Beijing.
    """
    if now is None:
        now = datetime.datetime.now(datetime.timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    now_utc = now.astimezone(datetime.timezone.utc)
    if explicit is not None and explicit.strip():
        value = explicit.strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError(f"REPORT_DATE must be YYYY-MM-DD, got {value!r}")
        try:
            datetime.date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"REPORT_DATE is not a calendar date: {value!r}") from exc
        return value
    if scheduled_cron is not None and scheduled_cron.strip():
        if scheduled_cron.strip() != SCHEDULE_CRON:
            raise ValueError(f"unsupported daily-report schedule: {scheduled_cron!r}")
        planned = now_utc.replace(hour=SCHEDULE_UTC_HOUR, minute=0, second=0, microsecond=0)
        if planned > now_utc:
            planned -= datetime.timedelta(days=1)
        return planned.astimezone(MARKET_TZ).date().isoformat()
    return now_utc.astimezone(MARKET_TZ).date().isoformat()


def missing_recent_snapshots(reports, today, days=GAP_LOOKBACK_DAYS):
    """Return missing daily CSV dates in the window before ``today``."""
    end = datetime.date.fromisoformat(today)
    missing = []
    for offset in range(days, 0, -1):
        day = (end - datetime.timedelta(days=offset)).isoformat()
        if not (Path(reports) / f"{day}.csv").is_file():
            missing.append(day)
    return missing


def add_gap_notice(report, reports, today, days=GAP_LOOKBACK_DAYS):
    """Put a visible warning under the title when recent snapshots are missing."""
    missing = missing_recent_snapshots(reports, today, days)
    if not missing:
        return report
    notice = (f"> **快照缺口提示**：此前 {days} 天缺少 {', '.join(missing)} 的日报快照。"
              "请核对调度与落盘日期；缺口不等同于休市。\n")
    title, separator, rest = report.partition("\n")
    return f"{title}\n\n{notice}{separator}{rest}"


def enforce_quality(csv_path):
    """Fail closed when a snapshot has no complete rows or is mostly partial.

    A run where every row is ``partial`` is a data-source failure, not a normal
    trading day: the workflow used to commit those snapshots while exiting 0.
    """
    rows = read_screen(csv_path)
    total = len(rows)
    complete = sum(1 for row in rows if row["score_status"] == "complete")
    partial = total - complete
    share = partial / total
    sidecar = Path(str(csv_path) + ".meta.json")
    try:
        version = json.loads(sidecar.read_text(encoding="utf-8")).get("akshare_version", "unknown")
    except (OSError, ValueError):
        version = "unknown"
    if complete < MIN_COMPLETE_ROWS or share > MAX_PARTIAL_SHARE:
        counts = {}
        for row in rows:
            for issue in (row.get("data_issues") or "").split(";"):
                if issue.strip():
                    counts[issue.strip()] = counts.get(issue.strip(), 0) + 1
        detail = ", ".join(f"{name} x{count}" for name, count in sorted(counts.items())) or "none"
        raise ValueError(
            f"degraded screen rejected: complete={complete}/{total}, "
            f"partial_share={share:.0%} (limit {MAX_PARTIAL_SHARE:.0%}), "
            f"akshare={version}; data_issues: {detail}"
        )
    return complete, partial


def main():
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    try:
        today = resolve_report_date(
            explicit=os.environ.get("REPORT_DATE"),
            scheduled_cron=os.environ.get("DAILY_REPORT_SCHEDULE"),
        )
    except ValueError as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        return 2
    csv_path = reports / f"{today}.csv"
    latest = reports / "latest.md"
    result = subprocess.run(
        [sys.executable, str(ROOT / "my-skills/buffett-value-investing/scripts/screen.py"),
         "--codes", CODES, "--top", "20", "--out", str(csv_path), "--sleep", "0.5"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    try:
        if result.returncode != 0 or not csv_path.is_file():
            raise ValueError("screening failed: " + (result.stderr or result.stdout or "no output")[-1000:])
        complete, partial = enforce_quality(csv_path)
        report = render_report(csv_path, today)
        journal = reports / "paper" / today
        if journal.exists():
            verify_seal(journal, "checksums.json")
            print("Existing first snapshot preserved; a rerun does not replace its frozen inputs.")
        else:
            create_journal(csv_path, journal, today, "market_snapshot")
        report = add_gap_notice(report, reports, today)
        report += f"\n[本日首次冻结的模拟观察清单](paper/{today}/INITIAL_REVIEW.md)（待建仓，不含虚构收益）。\n"
        latest.write_text(report, encoding="utf-8")
        print(f"OK: {csv_path}; complete={complete}, partial={partial}; quality report and pending paper snapshot saved.")
        return 0
    except (ValueError, OSError, KeyError) as exc:
        latest.write_text(f"# 每日筛选失败 · {today}\n\n本次没有新模拟记录；不得将失败当成正常筛选。\n\n```text\n{str(exc).replace('```', '')}\n```\n", encoding="utf-8")
        print(f"FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
