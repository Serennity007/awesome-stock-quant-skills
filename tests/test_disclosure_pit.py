import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "my-skills/disclosure-pit-rebuild/scripts/disclosure_pit.py"
DISCLOSURES = "code,name,report_period,scheduled_date,actual_date"
FUNDAMENTALS = "code,report_period,revenue,net_profit"

# Independently hand-checked constants for the synthetic fixture (see references/method.md).
# report_period + 120 days: 2023-12-31 -> 2024-04-29, 2024-03-31 -> 2024-07-29.
MEDIAN_GAP_DEFAULT = -50.5
MEDIAN_ABS_GAP_DEFAULT = 51.5
MEDIAN_GAP_LAG90 = -20.5
VISIBLE_AT_0421 = 1
VISIBLE_WITH_FALLBACK = 5


class DisclosurePitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def disclosures(self, rows, header=DISCLOSURES):
        return self.write("disclosures.csv", header + "\n" + "".join(row + "\n" for row in rows))

    def fundamentals(self, rows, header=FUNDAMENTALS):
        return self.write("fundamentals.csv", header + "\n" + "".join(row + "\n" for row in rows))

    def sample(self):
        d = self.disclosures([
            "600001,合成制造,2023-12-31,2024-04-15,2024-04-20",
            "600001,合成制造,2024-03-31,2024-04-25,2024-04-28",
            "600002,合成科技,2023-12-31,2024-04-20,2024-05-10",
            "600002,合成科技,2024-03-31,2024-04-28,2024-04-25",
            "600003,合成能源,2023-12-31,2024-04-25,",
            "600003,合成能源,2024-03-31,2024-04-30,",
        ])
        f = self.fundamentals([
            "600001,2023-12-31,120000000,15000000",
            "600001,2024-03-31,30000000,4000000",
            "600002,2023-12-31,80000000,9000000",
            "600002,2024-03-31,20000000,2500000",
            "600003,2023-12-31,50000000,3000000",
            "600003,2024-03-31,12000000,1000000",
        ])
        return d, f

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                              capture_output=True, text=True)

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

    # --- summary arithmetic ---------------------------------------------------

    def test_default_summary_matches_hand_calculation(self):
        d, f = self.sample()
        report = self.run_ok("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01")
        summary = report["summary"]
        self.assertEqual(summary["total_rows"], 6)
        self.assertEqual(summary["visible_rows"], 3)
        self.assertEqual(summary["pending_rows"], 1)
        self.assertEqual(summary["unresolved_rows"], 2)
        self.assertEqual(summary["look_ahead_violations"], 1)
        self.assertEqual(summary["conservative_rows"], 3)
        self.assertEqual(summary["median_lag_gap_days"], MEDIAN_GAP_DEFAULT)
        self.assertEqual(summary["min_lag_gap_days"], -95)
        self.assertEqual(summary["max_lag_gap_days"], 11)
        self.assertEqual(summary["median_abs_lag_gap_days"], MEDIAN_ABS_GAP_DEFAULT)
        self.assertEqual(summary["fields_exposed"], ["net_profit", "revenue"])

    def test_fixed_lag_dates_and_gaps(self):
        d, f = self.sample()
        report = self.run_ok("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01")
        rows = {(row["code"], row["report_period"]): row for row in report["rows"]}
        self.assertEqual(rows[("600001", "2023-12-31")]["fixed_lag_date"], "2024-04-29")
        self.assertEqual(rows[("600001", "2023-12-31")]["lag_gap_days"], -9)
        self.assertEqual(rows[("600001", "2024-03-31")]["fixed_lag_date"], "2024-07-29")
        self.assertEqual(rows[("600002", "2023-12-31")]["lag_gap_days"], 11)
        self.assertEqual(rows[("600002", "2023-12-31")]["pit_classification"], "look-ahead")

    def test_custom_lag_changes_classification(self):
        d, f = self.sample()
        report = self.run_ok("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01",
                             "--lag-days", "90")
        summary = report["summary"]
        self.assertEqual(summary["look_ahead_violations"], 2)
        self.assertEqual(summary["conservative_rows"], 2)
        self.assertEqual(summary["median_lag_gap_days"], MEDIAN_GAP_LAG90)
        self.assertEqual(summary["median_abs_lag_gap_days"], MEDIAN_ABS_GAP_DEFAULT)

    # --- visibility -----------------------------------------------------------

    def test_visibility_changes_with_as_of(self):
        d, f = self.sample()
        report = self.run_ok("--disclosures", d, "--fundamentals", f, "--as-of", "2024-04-21")
        summary = report["summary"]
        self.assertEqual(summary["visible_rows"], VISIBLE_AT_0421)
        self.assertEqual(summary["pending_rows"], 3)
        visible = [row for row in report["rows"] if row["visible"]]
        self.assertEqual(len(visible), VISIBLE_AT_0421)
        self.assertEqual(visible[0]["code"], "600001")
        self.assertEqual(visible[0]["report_period"], "2023-12-31")
        self.assertIsNone(report["matrix"][0]["periods"][1]["fields"]["revenue"])

    def test_scheduled_fallback(self):
        d, f = self.sample()
        report = self.run_ok("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01",
                             "--allow-scheduled-fallback")
        summary = report["summary"]
        self.assertEqual(summary["visible_rows"], VISIBLE_WITH_FALLBACK)
        self.assertEqual(summary["pending_rows"], 1)
        self.assertEqual(summary["unresolved_rows"], 2)
        fallback = [row for row in report["rows"] if row["visibility_basis"] == "scheduled-fallback"]
        self.assertEqual(len(fallback), 2)
        self.assertEqual({row["status"] for row in fallback}, {"visible-scheduled-fallback"})
        self.assertIsNone(fallback[0]["lag_gap_days"])
        self.assertIsNotNone(fallback[0]["fields"]["revenue"])

    def test_fields_subset_and_matrix_null(self):
        d, f = self.sample()
        report = self.run_ok("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01",
                             "--fields", "revenue")
        self.assertEqual(report["summary"]["fields_exposed"], ["revenue"])
        for row in report["rows"]:
            self.assertEqual(set(row["fields"]), {"revenue"})
            if not row["visible"]:
                self.assertIsNone(row["fields"]["revenue"])
        first = report["matrix"][0]
        self.assertEqual(first["code"], "600001")
        self.assertEqual(len(first["periods"]), 2)
        self.assertIsNotNone(first["periods"][0]["fields"]["revenue"])

    # --- metadata -------------------------------------------------------------

    def test_source_sha256_and_parameters(self):
        d, f = self.sample()
        report = self.run_ok("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01")
        self.assertEqual(report["source_sha256"]["disclosures"],
                         hashlib.sha256(d.read_bytes()).hexdigest())
        self.assertEqual(report["source_sha256"]["fundamentals"],
                         hashlib.sha256(f.read_bytes()).hexdigest())
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["parameters"]["as_of"], "2024-05-01")
        self.assertEqual(report["parameters"]["lag_days"], 120)
        self.assertFalse(report["parameters"]["allow_scheduled_fallback"])

    def test_row_order_independent(self):
        d, f = self.sample()
        reversed_d = self.write("rev-disc.csv", DISCLOSURES + "\n" + "\n".join(
            reversed(d.read_text(encoding="utf-8").splitlines()[1:])) + "\n")
        reversed_f = self.write("rev-fund.csv", FUNDAMENTALS + "\n" + "\n".join(
            reversed(f.read_text(encoding="utf-8").splitlines()[1:])) + "\n")
        a = self.run_ok("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01",
                        out=self.root / "a.json")
        b = self.run_ok("--disclosures", reversed_d, "--fundamentals", reversed_f,
                        "--as-of", "2024-05-01", out=self.root / "b.json")
        self.assertEqual([(r["code"], r["report_period"]) for r in a["rows"]],
                         [(r["code"], r["report_period"]) for r in b["rows"]])

    # --- errors ---------------------------------------------------------------

    def test_duplicate_disclosure_period(self):
        d = self.disclosures([
            "600001,A,2023-12-31,2024-04-15,2024-04-20",
            "600001,A,2023-12-31,2024-04-16,2024-04-21",
        ])
        f = self.fundamentals(["600001,2023-12-31,1,2"])
        self.run_err("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01")

    def test_bad_date_and_missing_columns(self):
        d = self.disclosures(["600001,A,2023/12/31,2024-04-15,2024-04-20"])
        f = self.fundamentals(["600001,2023-12-31,1,2"])
        self.run_err("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01")
        d2 = self.write("d2.csv", "code,name,report_period\n600001,A,2023-12-31\n")
        self.run_err("--disclosures", d2, "--fundamentals", f, "--as-of", "2024-05-01")

    def test_unmatched_pairs_and_non_finite_values(self):
        d, f = self.sample()
        missing_f = self.write("missing.csv", FUNDAMENTALS + "\n" +
                               "\n".join(f.read_text(encoding="utf-8").splitlines()[1:-1]) + "\n")
        self.run_err("--disclosures", d, "--fundamentals", missing_f, "--as-of", "2024-05-01")
        nan_f = self.fundamentals(["600001,2023-12-31,nan,2", "600001,2024-03-31,1,2"])
        self.run_err("--disclosures", d, "--fundamentals", nan_f, "--as-of", "2024-05-01")

    def test_invalid_arguments(self):
        d, f = self.sample()
        self.run_err("--disclosures", d, "--fundamentals", f, "--as-of", "2024/05/01")
        self.run_err("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01", "--lag-days", "-1")
        self.run_err("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01", "--fields", "revenue,revenue")

    def test_refuses_to_overwrite_output(self):
        d, f = self.sample()
        existing = self.root / "exists.json"
        existing.write_text("keep me\n", encoding="utf-8")
        run = self.run_cli("--disclosures", d, "--fundamentals", f, "--as-of", "2024-05-01",
                           "--out", existing)
        self.assertEqual(run.returncode, 2)
        self.assertIn("refusing to overwrite", run.stderr)
        self.assertEqual(existing.read_text(encoding="utf-8"), "keep me\n")


if __name__ == "__main__":
    unittest.main()
