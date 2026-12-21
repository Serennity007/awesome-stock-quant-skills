import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "my-skills/convertible-bond-premium/scripts/convertible_bond_premium.py"
REFS = ROOT / "my-skills/convertible-bond-premium/references"

# Hand-checked constants for the synthetic example (see references/method.md).
CB004_BEFORE_PREMIUM = -0.1333333333333333
CB004_AFTER_PREMIUM = -0.30666666666666664
CB004_PREMIUM_CHANGE = -0.17333333333333334

COMPACT_HEADER = "code,name,price,conv_price,stock_price,coupons,years_left,redemption_price"


class ConvertibleBondClauseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                              capture_output=True, text=True)

    def run_ok(self, *args, out=None):
        out = out or (self.root / "out.json")
        run = self.run_cli(*args, "--out", out)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(Path(out).is_file())
        return json.loads(Path(out).read_text(encoding="utf-8"))

    def run_err(self, *args):
        out = self.root / "bad.json"
        run = self.run_cli(*args, "--out", out)
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertIn("ERROR:", run.stderr)
        self.assertFalse(out.exists())
        return run

    def example(self, *extra):
        return self.run_ok("--csv", REFS / "example-bonds.csv",
                           "--stock-csv", REFS / "example-stock.csv",
                           "--clauses-csv", REFS / "example-clauses.csv",
                           "--reset-csv", REFS / "example-resets.csv", *extra)

    def cb004_clauses(self, report):
        item = next(item for item in report["clause_comparison"] if item["code"] == "CB004")
        return {clause["clause"]: clause for clause in item["clauses"]}

    # --- example comparison ----------------------------------------------------

    def test_three_clause_comparison_matches_hand_calculation(self):
        report = self.example()
        clauses = self.cb004_clauses(report)
        self.assertEqual(list(clauses), ["window-30-15", "tight-20-10", "reset-aware-30-15"])

        window = clauses["window-30-15"]
        self.assertEqual(window["status"], "triggered")
        self.assertEqual(window["count"], 30)
        self.assertEqual(window["observed_days"], 30)
        self.assertEqual(window["observed_start"], "2024-06-10")
        self.assertEqual(window["price_threshold_before"], 13.0)
        self.assertEqual(window["price_threshold_after"], 10.4)
        self.assertTrue(window["reset_applied"])

        tight = clauses["tight-20-10"]
        self.assertEqual(tight["status"], "triggered")
        self.assertEqual(tight["count"], 20)
        self.assertEqual(tight["observed_days"], 20)
        self.assertEqual(tight["observed_start"], "2024-06-24")
        self.assertEqual(tight["price_threshold_before"], 12.0)
        self.assertEqual(tight["price_threshold_after"], 9.6)

        reset_aware = clauses["reset-aware-30-15"]
        self.assertEqual(reset_aware["status"], "insufficient-history")
        self.assertEqual(reset_aware["count"], 15)
        self.assertEqual(reset_aware["observed_days"], 15)
        self.assertEqual(reset_aware["observed_start"], "2024-07-01")
        self.assertEqual(reset_aware["start_rule"], "since-reset")

        cb001 = next(item for item in report["clause_comparison"] if item["code"] == "CB001")
        self.assertTrue(all(clause["status"] == "no-stock-series" for clause in cb001["clauses"]))

    def test_clause_summary_groups_statuses_by_clause(self):
        report = self.example()
        summary = {item["clause"]: item for item in report["clause_summary"]}
        self.assertEqual(summary["window-30-15"]["triggered"], ["CB004"])
        self.assertEqual(summary["tight-20-10"]["triggered"], ["CB004"])
        self.assertEqual(summary["reset-aware-30-15"]["insufficient-history"], ["CB004"])
        for item in summary.values():
            self.assertEqual(item["no-stock-series"], ["CB001", "CB002", "CB003"])
        self.assertEqual(summary["window-30-15"]["trigger_ratio"], 1.3)
        self.assertEqual(summary["window-30-15"]["trigger_window"], 30)
        self.assertEqual(summary["window-30-15"]["trigger_days"], 15)

    def test_reset_premium_recalculation_is_hand_checkable(self):
        report = self.example()
        self.assertEqual(len(report["reset_scenarios"]), 1)
        scenario = report["reset_scenarios"][0]
        self.assertEqual(scenario["code"], "CB004")
        self.assertEqual(scenario["reset_date"], "2024-07-01")
        self.assertEqual(scenario["old_conv_price"], 10.0)
        self.assertEqual(scenario["new_conv_price"], 8.0)
        self.assertEqual(scenario["reset_discount_pct"], 20.0)
        self.assertAlmostEqual(scenario["before"]["conversion_shares"], 10.0, places=12)
        self.assertAlmostEqual(scenario["before"]["conversion_value"], 120.0, places=12)
        self.assertAlmostEqual(scenario["before"]["conversion_premium"], CB004_BEFORE_PREMIUM, places=12)
        self.assertAlmostEqual(scenario["after"]["conversion_shares"], 12.5, places=12)
        self.assertAlmostEqual(scenario["after"]["conversion_value"], 150.0, places=12)
        self.assertAlmostEqual(scenario["after"]["conversion_premium"], CB004_AFTER_PREMIUM, places=12)
        self.assertAlmostEqual(scenario["conversion_premium_change"], CB004_PREMIUM_CHANGE, places=12)
        self.assertLess(CB004_AFTER_PREMIUM, CB004_BEFORE_PREMIUM)

    def test_base_trigger_keeps_input_conv_price_view(self):
        report = self.example()
        row = next(item for item in report["rows"] if item["code"] == "CB004")
        self.assertEqual(row["trigger"]["status"], "triggered")
        self.assertEqual(row["trigger"]["count"], 16)
        self.assertEqual(row["trigger"]["price_threshold"], 13.0)

    # --- compact custom series -------------------------------------------------

    def compact(self, with_reset=True, with_clauses=True):
        bonds = self.write("bonds.csv", COMPACT_HEADER + "\n"
                           "B1,紧凑案例,104,10,12,,2,105\n")
        rows = ["date,code,close"]
        closes = [13.5] * 7 + [11.0] * 3
        for index, close in enumerate(closes):
            rows.append(f"2026-01-{index + 1:02d},B1,{close}")
        stock = self.write("stock.csv", "\n".join(rows) + "\n")
        clauses = self.write("clauses.csv",
                             "clause,trigger_ratio,trigger_window,trigger_days,start_rule\n"
                             "window-5-3,1.3,5,3,window\n"
                             "tight-3-2,1.2,3,2,window\n"
                             "reset-5-3,1.3,5,3,since-reset\n")
        resets = self.write("resets.csv", "code,reset_date,new_conv_price\nB1,2026-01-08,8.0\n")
        args = ["--csv", bonds, "--stock-csv", stock]
        if with_clauses:
            args += ["--clauses-csv", clauses]
        if with_reset:
            args += ["--reset-csv", resets]
        return args

    def test_compact_series_clause_differences(self):
        report = self.run_ok(*self.compact())
        clauses = {item["clause"]: item for item in report["clause_comparison"][0]["clauses"]}
        self.assertEqual(clauses["window-5-3"]["status"], "triggered")
        self.assertEqual(clauses["window-5-3"]["count"], 5)
        self.assertEqual(clauses["window-5-3"]["observed_start"], "2026-01-06")
        self.assertEqual(clauses["tight-3-2"]["status"], "triggered")
        self.assertEqual(clauses["tight-3-2"]["count"], 3)
        self.assertEqual(clauses["reset-5-3"]["status"], "insufficient-history")
        self.assertEqual(clauses["reset-5-3"]["count"], 3)
        self.assertEqual(clauses["reset-5-3"]["observed_days"], 3)
        self.assertEqual(clauses["reset-5-3"]["observed_start"], "2026-01-08")

    def test_since_reset_without_reset_falls_back_to_window(self):
        report = self.run_ok(*self.compact(with_reset=False))
        clauses = {item["clause"]: item for item in report["clause_comparison"][0]["clauses"]}
        self.assertEqual(clauses["reset-5-3"]["status"], "below")
        self.assertEqual(clauses["reset-5-3"]["count"], 2)
        self.assertEqual(clauses["reset-5-3"]["observed_days"], 5)
        self.assertFalse(clauses["reset-5-3"]["reset_applied"])
        self.assertEqual(report["reset_scenarios"], [])

    def test_clause_only_run_has_empty_reset_scenarios(self):
        report = self.run_ok(*self.compact(with_reset=False, with_clauses=True))
        self.assertEqual(report["reset_scenarios"], [])
        self.assertEqual(len(report["clause_comparison"]), 1)
        args = self.compact()
        plain = self.run_ok("--csv", args[1], "--stock-csv", args[3], out=self.root / "plain.json")
        self.assertEqual(plain["clause_comparison"], [])
        self.assertEqual(plain["clause_summary"], [])
        self.assertEqual(plain["reset_scenarios"], [])

    def test_clause_hashes_and_parameters(self):
        report = self.example()
        clauses = REFS / "example-clauses.csv"
        resets = REFS / "example-resets.csv"
        self.assertEqual(report["parameters"]["clause_sha256"], hashlib.sha256(clauses.read_bytes()).hexdigest())
        self.assertEqual(report["parameters"]["reset_sha256"], hashlib.sha256(resets.read_bytes()).hexdigest())
        self.assertEqual(report["parameters"]["clauses_csv"], "example-clauses.csv")
        self.assertEqual(report["parameters"]["reset_csv"], "example-resets.csv")

    # --- errors ---------------------------------------------------------------

    def test_invalid_clause_table_is_rejected(self):
        args = self.compact()
        for body in [
            "clause,trigger_ratio,trigger_window,trigger_days,start_rule\n"
            "dup,1.3,30,15,window\ndup,1.2,20,10,window\n",
            "clause,trigger_ratio,trigger_window,trigger_days,start_rule\nbad,1.3,30,15,calendar\n",
            "clause,trigger_ratio,trigger_window,trigger_days,start_rule\nbad,1.3,30,31,window\n",
            "clause,trigger_ratio,trigger_window,trigger_days\nmissing,1.3,30,15\n",
            "clause,trigger_ratio,trigger_window,trigger_days,start_rule\n",
        ]:
            with self.subTest(body=body):
                clauses = self.write("bad-clauses.csv", body)
                self.run_err("--csv", args[1], "--stock-csv", args[3], "--clauses-csv", clauses)

    def test_invalid_reset_table_is_rejected(self):
        args = self.compact()
        for body in [
            "code,reset_date,new_conv_price\nUNKNOWN,2026-01-08,8\n",
            "code,reset_date,new_conv_price\nB1,2026-01-08,8\nB1,2026-01-09,7\n",
            "code,reset_date,new_conv_price\nB1,2026/01/08,8\n",
            "code,reset_date,new_conv_price\nB1,2026-01-08,0\n",
            "code,new_conv_price\nB1,8\n",
        ]:
            with self.subTest(body=body):
                resets = self.write("bad-resets.csv", body)
                self.run_err("--csv", args[1], "--stock-csv", args[3], "--reset-csv", resets)


if __name__ == "__main__":
    unittest.main()
