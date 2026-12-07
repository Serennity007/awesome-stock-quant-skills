import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "my-skills/lockup-release-calendar/scripts/lockup_calendar.py"
EVENTS = "code,name,release_date,unlock_shares,float_shares,price_date,close_price"
PRICES = "date,code,close"
AS_OF = "2026-01-31"

# Hand-checked constants for the synthetic fixture (see references/method.md).
CALENDAR_CODES = ["600002", "600004"]
MEDIAN_EXCESS_PCT = 9.0
MEAN_EXCESS_PCT = 3.666667
WIN_RATE_PCT = 66.666667


def bdays(start, count):
    day = date.fromisoformat(start)
    days = []
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def linear_series(start, entry_index, entry_close, exit_index, exit_close, count=40):
    days = bdays(start, count)
    rows = []
    for index, day in enumerate(days):
        close = entry_close + (exit_close - entry_close) * (index - entry_index) / (exit_index - entry_index)
        rows.append((day, close))
    return rows


class LockupCalendarTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def events(self, rows, header=EVENTS):
        return self.write("events.csv", header + "\n" + "".join(row + "\n" for row in rows))

    def prices(self, rows, header=PRICES):
        return self.write("prices.csv", header + "\n" + "".join(row + "\n" for row in rows))

    def sample_events(self):
        return self.events([
            "600001,合成机械,2025-12-15,10000000,100000000,2026-01-30,10.00",
            "600002,合成科技,2026-02-10,30000000,120000000,2026-01-30,5.00",
            "600003,合成能源,2025-11-05,5000000,50000000,2026-01-30,20.00",
            "600004,合成医药,2026-03-20,8000000,80000000,2026-01-30,12.50",
            "600005,合成消费,2025-10-15,4000000,40000000,2026-01-30,15.00",
        ])

    def sample_prices(self):
        rows = []
        for day, close in linear_series("2025-12-03", 3, 100, 28, 120):
            rows.append(f"{day},600001,{close:.2f}")
        for day, close in linear_series("2025-10-24", 3, 50, 28, 45):
            rows.append(f"{day},600003,{close:.2f}")
        for day, close in linear_series("2025-10-03", 3, 20, 28, 22):
            rows.append(f"{day},600005,{close:.2f}")
        for day, close in [("2025-10-08", 100), ("2025-10-29", 100), ("2025-11-12", 101),
                           ("2025-12-03", 98), ("2025-12-08", 100), ("2026-01-12", 110)]:
            rows.append(f"{day},BENCHMARK,{close:.2f}")
        return self.prices(rows)

    def sample(self):
        return self.sample_events(), self.sample_prices()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)

    def run_ok(self, *args, out=None):
        target = out or (self.root / "out.json")
        run = self.run_cli(*args, "--out", target)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(Path(target).is_file())
        return json.loads(Path(target).read_text(encoding="utf-8"))

    def run_err(self, *args):
        run = self.run_cli(*args, "--out", self.root / "out.json")
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertIn("ERROR:", run.stderr)
        self.assertFalse((self.root / "out.json").exists())
        return run

    # --- calendar -------------------------------------------------------------

    def test_future_calendar_ranks_by_unlock_ratio_and_hand_values(self):
        e, p = self.sample()
        report = self.run_ok("--events", e, "--prices", p, "--as-of", AS_OF)
        calendar = report["calendar"]
        self.assertEqual([entry["code"] for entry in calendar], CALENDAR_CODES)
        first, second = calendar
        self.assertEqual(first["rank"], 1)
        self.assertEqual(first["days_until"], 10)
        self.assertEqual(first["unlock_value"], 150000000.0)
        self.assertEqual(first["float_market_cap"], 600000000.0)
        self.assertEqual(first["unlock_ratio_pct"], 25.0)
        self.assertEqual(second["rank"], 2)
        self.assertEqual(second["days_until"], 48)
        self.assertEqual(second["unlock_value"], 100000000.0)
        self.assertEqual(second["unlock_ratio_pct"], 10.0)
        self.assertEqual(report["calendar_summary"], {
            "events_total": 5, "future_events": 2, "horizon_end": "2026-05-01",
            "max_unlock_ratio_pct": 25.0, "top_code": "600002",
        })

    def test_as_of_earlier_moves_event_into_calendar(self):
        e, p = self.sample()
        earlier = self.write("events-earlier.csv",
                             e.read_text(encoding="utf-8").replace("2026-01-30", "2025-12-01"))
        report = self.run_ok("--events", earlier, "--prices", p, "--as-of", "2025-12-10",
                             "--horizon-days", "120")
        self.assertEqual([entry["code"] for entry in report["calendar"]],
                         ["600002", "600001", "600004"])
        self.assertEqual(report["calendar"][1]["days_until"], 5)
        self.assertEqual(report["event_study"]["summary"]["evaluated_events"], 2)
        self.assertEqual(report["event_study"]["summary"]["median_excess_return_pct"], 0.5)
        self.assertEqual(report["event_study"]["summary"]["win_rate_pct"], 50.0)

    def test_window_extends_past_as_of_is_skipped(self):
        e, p = self.sample()
        earlier = self.write("events-pit.csv",
                             e.read_text(encoding="utf-8").replace("2026-01-30", "2026-01-09"))
        report = self.run_ok("--events", earlier, "--prices", p, "--as-of", "2026-01-10")
        self.assertEqual([(item["code"], item["reason"]) for item in report["event_study"]["skipped"]],
                         [("600001", "window_extends_past_as_of")])
        self.assertEqual(report["event_study"]["summary"]["evaluated_events"], 2)
        self.assertEqual(report["event_study"]["summary"]["skipped_events"], 1)

    def test_horizon_excludes_far_event(self):
        e, p = self.sample()
        report = self.run_ok("--events", e, "--prices", p, "--as-of", AS_OF, "--horizon-days", "30")
        self.assertEqual([entry["code"] for entry in report["calendar"]], ["600002"])
        self.assertEqual(report["calendar_summary"]["future_events"], 1)

    def test_empty_calendar_is_not_an_error(self):
        e, p = self.sample()
        report = self.run_ok("--events", e, "--prices", p, "--as-of", "2026-04-01")
        self.assertEqual(report["calendar"], [])
        self.assertIsNone(report["calendar_summary"]["top_code"])
        self.assertIsNone(report["calendar_summary"]["max_unlock_ratio_pct"])
        self.assertEqual(report["event_study"]["summary"]["skipped_events"], 2)

    # --- event study ----------------------------------------------------------

    def test_event_study_returns_median_and_win_rate_match_hand_calculation(self):
        e, p = self.sample()
        report = self.run_ok("--events", e, "--prices", p, "--as-of", AS_OF)
        records = {record["code"]: record for record in report["event_study"]["events"]}
        self.assertEqual(records["600001"]["entry_date"], "2025-12-08")
        self.assertEqual(records["600001"]["exit_date"], "2026-01-12")
        self.assertEqual(records["600001"]["stock_return_pct"], 20.0)
        self.assertEqual(records["600001"]["benchmark_return_pct"], 10.0)
        self.assertEqual(records["600001"]["excess_return_pct"], 10.0)
        self.assertEqual(records["600003"]["excess_return_pct"], -8.0)
        self.assertEqual(records["600005"]["excess_return_pct"], 9.0)
        summary = report["event_study"]["summary"]
        self.assertEqual(summary["historical_events"], 3)
        self.assertEqual(summary["evaluated_events"], 3)
        self.assertEqual(summary["skipped_events"], 0)
        self.assertEqual(summary["wins"], 2)
        self.assertAlmostEqual(summary["win_rate_pct"], WIN_RATE_PCT, places=6)
        self.assertAlmostEqual(summary["median_excess_return_pct"], MEDIAN_EXCESS_PCT, places=6)
        self.assertAlmostEqual(summary["mean_excess_return_pct"], MEAN_EXCESS_PCT, places=6)
        self.assertEqual(summary["sample_start"], "2025-10-08")
        self.assertEqual(summary["sample_end"], "2026-01-12")
        self.assertEqual(summary["window"], {"pre_days": 5, "post_days": 20})
        self.assertEqual(summary["benchmark"], "BENCHMARK")

    def test_missing_benchmark_window_skips_event(self):
        e, p = self.sample()
        text = p.read_text(encoding="utf-8").replace("2025-12-03,BENCHMARK,98.00\n", "")
        p = self.write("prices-no-bench.csv", text)
        report = self.run_ok("--events", e, "--prices", p, "--as-of", AS_OF)
        skipped = report["event_study"]["skipped"]
        self.assertEqual([(item["code"], item["reason"]) for item in skipped],
                         [("600003", "benchmark_window_missing")])
        summary = report["event_study"]["summary"]
        self.assertEqual(summary["evaluated_events"], 2)
        self.assertEqual(summary["skipped_events"], 1)
        self.assertAlmostEqual(summary["median_excess_return_pct"], 9.5, places=6)
        self.assertAlmostEqual(summary["win_rate_pct"], 100.0, places=6)

    def test_insufficient_price_window_and_missing_code_are_skipped(self):
        e, p = self.sample()
        rows = [line for line in p.read_text(encoding="utf-8").splitlines()[1:] if ",600003," not in line]
        p = self.write("prices-no-600003.csv", PRICES + "\n" + "\n".join(rows) + "\n")
        report = self.run_ok("--events", e, "--prices", p, "--as-of", AS_OF,
                             out=self.root / "no-code.json")
        self.assertEqual([(item["code"], item["reason"]) for item in report["event_study"]["skipped"]],
                         [("600003", "no_price_rows")])

        e, p = self.sample()
        short_rows = [line for line in p.read_text(encoding="utf-8").splitlines()[1:] if ",600005," not in line]
        short = linear_series("2025-10-03", 3, 20, 28, 22, count=10)
        short_rows += [f"{day},600005,{close:.2f}" for day, close in short]
        p = self.write("prices-short-600005.csv", PRICES + "\n" + "\n".join(short_rows) + "\n")
        report = self.run_ok("--events", e, "--prices", p, "--as-of", AS_OF,
                             out=self.root / "short.json")
        self.assertEqual([(item["code"], item["reason"]) for item in report["event_study"]["skipped"]],
                         [("600005", "insufficient_price_window")])

    # --- metadata -------------------------------------------------------------

    def test_source_sha256_and_parameters(self):
        e, p = self.sample()
        report = self.run_ok("--events", e, "--prices", p, "--as-of", AS_OF)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["source_sha256"]["events"], hashlib.sha256(e.read_bytes()).hexdigest())
        self.assertEqual(report["source_sha256"]["prices"], hashlib.sha256(p.read_bytes()).hexdigest())
        self.assertEqual(report["parameters"]["as_of"], AS_OF)
        self.assertEqual(report["parameters"]["horizon_days"], 90)
        self.assertEqual(report["parameters"]["pre_days"], 5)
        self.assertEqual(report["parameters"]["post_days"], 20)
        self.assertEqual(report["parameters"]["benchmark"], "BENCHMARK")

    # --- errors ---------------------------------------------------------------

    def test_refuses_to_overwrite_output(self):
        e, p = self.sample()
        existing = self.root / "exists.json"
        existing.write_text("keep me\n", encoding="utf-8")
        run = self.run_cli("--events", e, "--prices", p, "--as-of", AS_OF, "--out", existing)
        self.assertEqual(run.returncode, 2)
        self.assertIn("refusing to overwrite", run.stderr)
        self.assertEqual(existing.read_text(encoding="utf-8"), "keep me\n")

    def test_duplicate_event_and_price_rows_are_rejected(self):
        e2, p = self.sample()
        e = self.write("events-duplicate.csv", EVENTS + "\n" + "\n".join([
            "600001,A,2026-01-15,10000000,100000000,2026-01-30,10.00",
            "600001,A,2026-01-15,10000000,100000000,2026-01-30,10.00",
        ]) + "\n")
        self.run_err("--events", e, "--prices", p, "--as-of", AS_OF)

        p2 = self.write("prices-duplicate.csv", PRICES + "\n" + "\n".join([
            "2026-01-08,600001,100.00",
            "2026-01-08,600001,101.00",
            "2026-01-08,BENCHMARK,100.00",
        ]) + "\n")
        self.run_err("--events", e2, "--prices", p2, "--as-of", AS_OF)

    def test_invalid_numeric_values_are_rejected(self):
        _, p = self.sample()
        for row in [
            "600001,A,2026-01-15,0,100000000,2026-01-30,10.00",
            "600001,A,2026-01-15,10000000,-1,2026-01-30,10.00",
            "600001,A,2026-01-15,10000000,100000000,2026-01-30,0",
            "600001,A,2026-01-15,10000000,100000000,2026-01-30,nan",
        ]:
            with self.subTest(row=row):
                e = self.events([row])
                self.run_err("--events", e, "--prices", p, "--as-of", AS_OF)

    def test_missing_columns_bad_dates_and_future_price_date_are_rejected(self):
        _, p = self.sample()
        e = self.write("events-missing.csv", "code,name,release_date\n600001,A,2026-01-15\n")
        self.run_err("--events", e, "--prices", p, "--as-of", AS_OF)

        e = self.events(["600001,A,2026/01/15,1,2,2026-01-30,3"])
        self.run_err("--events", e, "--prices", p, "--as-of", AS_OF)

        e = self.events(["600001,A,2026-01-15,1,2,2026-02-01,3"])
        self.run_err("--events", e, "--prices", p, "--as-of", AS_OF)

        e2, _ = self.sample()
        p_bad = self.write("prices-bad.csv", "date,code\n2026-01-08,600001\n")
        self.run_err("--events", e2, "--prices", p_bad, "--as-of", AS_OF)

    def test_invalid_window_flags_are_rejected(self):
        e, p = self.sample()
        self.run_err("--events", e, "--prices", p, "--as-of", AS_OF, "--horizon-days", "0")
        self.run_err("--events", e, "--prices", p, "--as-of", AS_OF, "--pre-days", "-1")
        self.run_err("--events", e, "--prices", p, "--as-of", AS_OF, "--post-days", "-1")
        self.run_err("--events", e, "--prices", p, "--as-of", AS_OF, "--pre-days", "0", "--post-days", "0")


if __name__ == "__main__":
    unittest.main()
