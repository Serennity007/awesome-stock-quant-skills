import csv
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "my-skills/factor-ic-decay/scripts/factor_ic_decay.py"
FACTORS = "date,code,factor_value"
PRICES = "date,code,close"
DATES = ["2025-01-31", "2025-02-28", "2025-03-31", "2025-04-30", "2025-05-30", "2025-06-30"]
CODES = [f"6000{i:02d}" for i in range(1, 11)]
RETURNS = [
    [0, 1, 3, 2, 5, 4, 7, 6, 9, 8],
    [3, 0, 1, 2, 5, 6, 7, 4, 8, 9],
    [1, 0, 3, 2, 9, 5, 6, 4, 8, 7],
    [0, 6, 1, 4, 5, 2, 8, 3, 7, 9],
    [1, 6, 3, 0, 5, 7, 2, 8, 4, 9],
]
FACTOR_VALUES = [
    [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    [1, 2, 3, 4, 5, 6, 7, 10, 9, 8],
    [1, 2, 3, 4, 5, 6, 7, 10, 9, 8],
    [1, 2, 3, 4, 5, 6, 7, 10, 9, 8],
]

# Hand-checked constants for this synthetic fixture (see references/method.md).
IC_VALUES = [0.951515152, 0.854545455, 0.745454545, 0.503030303, 0.527272727]
IC_MEAN = 0.716363636
IC_STD = 0.197802436
ICIR = 3.621611805
NW_T_LAG3 = 8.086639076
NW_T_LAG2 = 7.437310841
LAYER_ANNUALIZED = [23.872053, 28.3243, 85.840538, 105.823141, 127.758005]
TOP_BOTTOM = 103.885952
TURNOVER = 0.125
IC_AUTOCORR = 0.451408187
HALF_LIFE = 0.871463104


class FactorIcDecayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def sample(self):
        factor_rows = [FACTORS]
        price_rows = [PRICES]
        prices = [100.0] * len(CODES)
        for index, day in enumerate(DATES):
            for code_index, code in enumerate(CODES):
                factor_rows.append(f"{day},{code},{FACTOR_VALUES[index][code_index]}")
            if index > 0:
                for code_index in range(len(CODES)):
                    prices[code_index] *= 1 + RETURNS[index - 1][code_index] / 100
            for code_index, code in enumerate(CODES):
                price_rows.append(f"{day},{code},{prices[code_index]:.6f}")
        return (self.write("factors.csv", "\n".join(factor_rows) + "\n"),
                self.write("prices.csv", "\n".join(price_rows) + "\n"))

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                              capture_output=True, text=True)

    def run_ok(self, *args, out=None, ic=None):
        out = out or (self.root / "out.json")
        ic = ic or (self.root / "monthly-ic.csv")
        run = self.run_cli(*args, "--out", out, "--ic-csv", ic)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(Path(out).is_file())
        self.assertTrue(Path(ic).is_file())
        return json.loads(Path(out).read_text(encoding="utf-8"))

    def run_err(self, *args, out=None, ic=None):
        out = out or (self.root / "bad.json")
        ic = ic or (self.root / "bad.csv")
        run = self.run_cli(*args, "--out", out, "--ic-csv", ic)
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertIn("ERROR:", run.stderr)
        self.assertFalse(Path(out).exists())
        self.assertFalse(Path(ic).exists())
        return run

    # --- IC summary -----------------------------------------------------------

    def test_ic_summary_matches_hand_calculation(self):
        factors, prices = self.sample()
        report = self.run_ok("--factors", factors, "--prices", prices)
        summary = report["ic_summary"]
        self.assertEqual(summary["observations"], 5)
        self.assertAlmostEqual(summary["mean"], IC_MEAN, places=6)
        self.assertAlmostEqual(summary["std"], IC_STD, places=6)
        self.assertAlmostEqual(summary["icir"], ICIR, places=6)
        self.assertAlmostEqual(summary["newey_west_t"], NW_T_LAG3, places=6)
        self.assertEqual(summary["newey_west_lag"], 3)
        self.assertEqual(summary["positive_ratio"], 1.0)
        self.assertEqual(report["sample"], {"start": DATE_START, "end": DATE_END})

    def test_nw_lag_changes_the_t_statistic(self):
        factors, prices = self.sample()
        report = self.run_ok("--factors", factors, "--prices", prices, "--nw-lag", "2",
                             out=self.root / "lag2.json", ic=self.root / "lag2.csv")
        self.assertAlmostEqual(report["ic_summary"]["newey_west_t"], NW_T_LAG2, places=6)
        self.assertEqual(report["ic_summary"]["newey_west_lag"], 2)

    def test_layer_annualized_returns_and_monotonicity(self):
        factors, prices = self.sample()
        report = self.run_ok("--factors", factors, "--prices", prices)
        layers = report["layer_summary"]
        self.assertEqual([item["layer"] for item in layers], [0, 1, 2, 3, 4])
        for item, expected in zip(layers, LAYER_ANNUALIZED):
            self.assertAlmostEqual(item["annualized_return_pct"], expected, places=5)
        self.assertAlmostEqual(report["layer_monotonicity"], 1.0, places=6)
        self.assertAlmostEqual(report["top_minus_bottom_annualized_pct"], TOP_BOTTOM, places=5)

    def test_periods_per_year_controls_annualisation(self):
        factors, prices = self.sample()
        report = self.run_ok("--factors", factors, "--prices", prices, "--periods-per-year", "1",
                             out=self.root / "y1.json", ic=self.root / "y1.csv")
        self.assertEqual([item["annualized_return_pct"] for item in report["layer_summary"]],
                         [1.8, 2.1, 5.3, 6.2, 7.1])

    def test_turnover_and_half_life(self):
        factors, prices = self.sample()
        report = self.run_ok("--factors", factors, "--prices", prices)
        self.assertAlmostEqual(report["turnover"]["top_layer_average"], TURNOVER, places=6)
        self.assertEqual(report["turnover"]["transitions"], 4)
        self.assertAlmostEqual(report["half_life"]["ic_autocorrelation"], IC_AUTOCORR, places=6)
        self.assertAlmostEqual(report["half_life"]["periods"], HALF_LIFE, places=6)

    def test_periods_and_monthly_ic_csv(self):
        factors, prices = self.sample()
        report = self.run_ok("--factors", factors, "--prices", prices)
        periods = report["periods"]
        self.assertEqual(len(periods), 5)
        self.assertEqual(periods[0]["date"], "2025-01-31")
        self.assertEqual(periods[0]["forward_end"], "2025-02-28")
        self.assertEqual(periods[0]["layer_returns_pct"], [0.5, 2.5, 4.5, 6.5, 8.5])
        self.assertEqual(periods[0]["top_layer_codes"], ["600009", "600010"])
        self.assertEqual(periods[0]["rank_ic"], IC_VALUES[0])

        with (self.root / "monthly-ic.csv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 5)
        self.assertEqual(list(rows[0]), ["date", "forward_end", "observations", "rank_ic"])
        self.assertEqual(rows[0]["date"], "2025-01-31")
        self.assertEqual(rows[0]["forward_end"], "2025-02-28")
        self.assertEqual(rows[0]["observations"], "10")
        self.assertAlmostEqual(float(rows[0]["rank_ic"]), IC_VALUES[0], places=9)
        self.assertEqual([float(row["rank_ic"]) for row in rows], IC_VALUES)

    def test_source_sha256_and_parameters(self):
        factors, prices = self.sample()
        report = self.run_ok("--factors", factors, "--prices", prices)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["source_sha256"]["factors"], hashlib.sha256(factors.read_bytes()).hexdigest())
        self.assertEqual(report["source_sha256"]["prices"], hashlib.sha256(prices.read_bytes()).hexdigest())
        self.assertEqual(report["parameters"]["periods_per_year"], 12)
        self.assertEqual(report["parameters"]["nw_lag"], 3)
        self.assertEqual(report["parameters"]["quantiles"], 5)
        self.assertEqual(report["parameters"]["min_names"], 10)

    # --- skipped periods ------------------------------------------------------

    def test_too_few_names_skips_period(self):
        factors, prices = self.sample()
        text = prices.read_text(encoding="utf-8").replace("2025-02-28,600001,", "2025-02-28,600001-missing,")
        prices = self.write("prices-missing.csv", text)
        report = self.run_ok("--factors", factors, "--prices", prices,
                             out=self.root / "skip.json", ic=self.root / "skip.csv")
        self.assertEqual(report["ic_summary"]["observations"], 3)
        self.assertEqual(report["ic_summary"]["newey_west_lag"], 2)
        self.assertEqual(report["ic_summary"]["newey_west_lag_requested"], 3)
        self.assertEqual(report["skipped_periods"][0]["reason"], "too_few_names")
        self.assertEqual(report["skipped_periods"][0]["date"], "2025-01-31")
        self.assertEqual(report["dropped_observations"], 2)

    def test_degenerate_ic_skips_period(self):
        factors, prices = self.sample()
        lines = factors.read_text(encoding="utf-8").splitlines()
        lines = [line if not line.startswith("2025-01-31,") else line.rsplit(",", 1)[0] + ",1" for line in lines]
        factors = self.write("factors-flat.csv", "\n".join(lines) + "\n")
        report = self.run_ok("--factors", factors, "--prices", prices,
                             out=self.root / "degenerate.json", ic=self.root / "degenerate.csv")
        self.assertEqual(report["ic_summary"]["observations"], 4)
        self.assertEqual(report["skipped_periods"][0]["reason"], "degenerate_ic")
        self.assertEqual(report["skipped_periods"][0]["date"], "2025-01-31")

    def test_no_valid_period_is_an_error(self):
        factors = self.write("small-factors.csv", FACTORS + "\n2025-01-31,600001,1\n2025-02-28,600001,2\n")
        prices = self.write("small-prices.csv", PRICES + "\n2025-01-31,600001,100\n2025-02-28,600001,101\n")
        self.run_err("--factors", factors, "--prices", prices, out=self.root / "none.json",
                     ic=self.root / "none.csv")

    # --- errors ---------------------------------------------------------------

    def test_outputs_refuse_overwrite(self):
        factors, prices = self.sample()
        existing_json = self.root / "exists.json"
        existing_json.write_text("keep me\n", encoding="utf-8")
        run = self.run_cli("--factors", factors, "--prices", prices,
                           "--out", existing_json, "--ic-csv", self.root / "new.csv")
        self.assertEqual(run.returncode, 2)
        self.assertIn("refusing to overwrite", run.stderr)
        self.assertEqual(existing_json.read_text(encoding="utf-8"), "keep me\n")

        existing_csv = self.root / "exists.csv"
        existing_csv.write_text("keep me\n", encoding="utf-8")
        run = self.run_cli("--factors", factors, "--prices", prices,
                           "--out", self.root / "new.json", "--ic-csv", existing_csv)
        self.assertEqual(run.returncode, 2)
        self.assertIn("refusing to overwrite", run.stderr)
        self.assertEqual(existing_csv.read_text(encoding="utf-8"), "keep me\n")

    def test_duplicate_rows_are_rejected(self):
        factors, prices = self.sample()
        duplicate = self.write("dup-factors.csv", factors.read_text(encoding="utf-8") + "2025-01-31,600001,1\n")
        self.run_err("--factors", duplicate, "--prices", prices, out=self.root / "a.json", ic=self.root / "a.csv")
        duplicate_price = self.write("dup-prices.csv", prices.read_text(encoding="utf-8") + "2025-01-31,600001,100\n")
        self.run_err("--factors", factors, "--prices", duplicate_price, out=self.root / "b.json", ic=self.root / "b.csv")

    def test_invalid_values_dates_and_columns_are_rejected(self):
        factors, prices = self.sample()
        bad_factor = self.write("bad-factor.csv", factors.read_text(encoding="utf-8").replace(
            "2025-01-31,600001,1", "2025-01-31,600001,nan"))
        self.run_err("--factors", bad_factor, "--prices", prices, out=self.root / "c.json", ic=self.root / "c.csv")
        bad_price = self.write("bad-price.csv", prices.read_text(encoding="utf-8").replace(
            "2025-01-31,600001,100.000000", "2025-01-31,600001,0"))
        self.run_err("--factors", factors, "--prices", bad_price, out=self.root / "d.json", ic=self.root / "d.csv")
        bad_date = self.write("bad-date.csv", factors.read_text(encoding="utf-8").replace("2025-01-31", "2025/01/31"))
        self.run_err("--factors", bad_date, "--prices", prices, out=self.root / "e.json", ic=self.root / "e.csv")
        missing = self.write("missing.csv", "date,code\n2025-01-31,600001\n")
        self.run_err("--factors", missing, "--prices", prices, out=self.root / "f.json", ic=self.root / "f.csv")

    def test_invalid_arguments_are_rejected(self):
        factors, prices = self.sample()
        self.run_err("--factors", factors, "--prices", prices, "--periods-per-year", "0",
                     out=self.root / "g.json", ic=self.root / "g.csv")
        self.run_err("--factors", factors, "--prices", prices, "--nw-lag", "-1",
                     out=self.root / "h.json", ic=self.root / "h.csv")
        same = self.root / "same.out"
        self.run_err("--factors", factors, "--prices", prices, out=same, ic=same)


DATE_START = DATES[0]
DATE_END = DATES[-1]


if __name__ == "__main__":
    unittest.main()
