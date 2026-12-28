import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
import io

import pandas as pd

SCRIPTS = Path(__file__).resolve().parents[1] / "my-skills/buffett-value-investing/scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("buffett_screen", SCRIPTS / "screen.py")
screen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(screen)
from research_data import annual_rows, valuation_snapshot
spec = importlib.util.spec_from_file_location("buffett_analyze", SCRIPTS / "analyze.py")
analyze = importlib.util.module_from_spec(spec)
spec.loader.exec_module(analyze)


class BuffettDataTests(unittest.TestCase):
    # Shape returned by akshare >= 1.20.52 for one annual statement: numeric values,
    # one column per report item, and report dates as YYYYMMDD strings.
    NEW_STATEMENT = pd.DataFrame({
        "报告日": ["20221231", "20231231", "20241231"],
        "营业总收入": [1000.0, 1100.0, 1200.0],
        "营业收入": [1000.0, 1100.0, 1200.0],
        "营业成本": [400.0, 440.0, 480.0],
        "经营活动产生的现金流量净额": [200.0, 210.0, 220.0],
    })

    def test_report_frame_uses_new_akshare_keywords(self):
        calls = []

        def fetch(symbol, indicator):
            calls.append((symbol, indicator))
            return self.NEW_STATEMENT.copy()

        frame = screen.report_frame("600519", "利润表", fetch=fetch)
        self.assertEqual(calls, [("600519", "利润表")])
        self.assertEqual(frame["报告日"].tolist(), ["20221231", "20231231", "20241231"])

    def test_report_frame_keeps_legacy_akshare_keywords(self):
        calls = []

        def fetch(stock, symbol):
            calls.append((stock, symbol))
            return self.NEW_STATEMENT.copy()

        screen.report_frame("600519", "利润表", fetch=fetch)
        self.assertEqual(calls, [("600519", "利润表")])

    def test_new_akshare_shape_yields_gross_and_cashflow_history(self):
        def fetch(code, kind):
            return self.NEW_STATEMENT.copy()

        with patch.object(screen, "report_frame", side_effect=fetch), patch.object(screen.time, "sleep"):
            gross = screen.gross_margins("600519")
            cash = screen.cashflow_values("600519")
        # Hand check: (1000-400)/1000, (1100-440)/1100, (1200-480)/1200 are all 60%.
        self.assertEqual(len(gross), 3)
        self.assertAlmostEqual(float(gross.mean()), 60.0, places=6)
        self.assertEqual(int((cash > 0).sum()), 3)

    def valuation(self, frame):
        with patch.object(screen, "_retry_call", return_value=frame):
            return screen.valuation_percentile("600519")

    def frame(self, as_of=None):
        cutoff = pd.Timestamp(as_of).normalize() if as_of is not None else pd.Timestamp.now().normalize()
        dates = pd.bdate_range(end=cutoff - pd.offsets.BDay(1), periods=80)
        return pd.DataFrame({"数据日期": dates, "PE(TTM)": range(1, 81), "市净率": [2.0] * 80, "当日收盘价": [100.0] * 80})

    def test_fixture_has_80_observations_across_weekends(self):
        for day in ("2026-10-24", "2026-10-25", "2026-10-26"):
            with self.subTest(day=day):
                frame = self.frame(day)
                self.assertEqual(len(frame), 80)
                self.assertLess(frame["数据日期"].iloc[-1], pd.Timestamp(day))
                self.assertLess(frame["数据日期"].iloc[-1].weekday(), 5)

    def test_invalid_latest_pe_cannot_reuse_an_old_positive_pe(self):
        frame = self.frame()
        frame.loc[79, "PE(TTM)"] = -1
        pe, _ = self.valuation(frame)
        self.assertIsNone(pe)

    def test_valuation_sorts_by_date_instead_of_input_order(self):
        self.assertEqual(self.valuation(self.frame()), self.valuation(self.frame().iloc[::-1]))

    def test_ttm_is_chosen_even_when_static_pe_is_first(self):
        frame = self.frame()
        frame.insert(1, "PE(静)", list(range(80, 0, -1)))
        pe, _ = self.valuation(frame)
        self.assertEqual(pe, 1.0)

    def test_old_history_outside_five_years_is_excluded(self):
        frame = self.frame()
        old = frame.copy()
        old["数据日期"] -= pd.DateOffset(years=8)
        old["PE(TTM)"] = 1000
        self.assertEqual(self.valuation(frame), self.valuation(pd.concat([old, frame])))

    def test_one_gross_margin_observation_is_not_five_year_stability(self):
        ind = pd.DataFrame({"日期": pd.date_range("2020-12-31", periods=5, freq="YE"),
                            "净资产收益率(%)": [20] * 5, "资产负债率(%)": [30] * 5})
        with patch.object(screen, "annual_fin_indicator", return_value=ind), \
             patch.object(screen, "gross_margins", return_value=pd.Series([50.0])), \
             patch.object(screen, "cashflow_values", return_value=pd.Series([1] * 5)), \
             patch.object(screen, "valuation_data", return_value={"pe_pct": 0.1, "pb_pct": 0.1, "date": "2026-10-23"}), \
             patch.object(screen.time, "sleep"):
            row = screen.score_one("600519")
        self.assertLessEqual(row["gross_score"], 10)
        self.assertEqual(row["decision"], "needs_data")

    def test_mixed_report_dates_and_future_rows(self):
        frame = pd.DataFrame({"日期": [20241231, "2023-12-31 00:00:00", "2099-12-31", "2024-06-30"]})
        result = annual_rows(frame, "日期", as_of="2026-10-24")
        self.assertEqual(list(result["日期"].dt.year), [2023, 2024])

    def test_conflicting_duplicate_dates_are_rejected(self):
        frame = self.frame()
        duplicate = frame.iloc[-1:].assign(**{"PE(TTM)": 999})
        with self.assertRaisesRegex(ValueError, "conflicting"):
            valuation_snapshot(pd.concat([frame, duplicate]))

    def test_missing_cashflow_and_latest_debt_cannot_pass_as_complete(self):
        ind = pd.DataFrame({"日期": pd.date_range("2020-12-31", periods=5, freq="YE"),
                            "净资产收益率(%)": [20] * 5, "资产负债率(%)": [30, 30, 30, 30, None]})
        with patch.object(screen, "annual_fin_indicator", return_value=ind), \
             patch.object(screen, "gross_margins", return_value=pd.Series([50.0] * 5)), \
             patch.object(screen, "cashflow_values", return_value=pd.Series(dtype=float)), \
             patch.object(screen, "valuation_data", return_value={"pe_pct": 0.1, "pb_pct": 0.1, "date": "2026-10-23"}), \
             patch.object(screen.time, "sleep"):
            row = screen.score_one("600519")
        self.assertEqual(row["decision"], "needs_data")
        self.assertEqual(row["debt_score"], 0)
        self.assertIn("cashflow_history_incomplete", row["data_issues"])
        self.assertIn("latest_debt_missing", row["data_issues"])

    def test_analysis_does_not_mix_new_price_with_older_pe(self):
        snapshot = {"date": "2026-10-23", "pe": 10, "pe_q25": 8, "pe_q50": 12, "close": 100}
        trend = pd.DataFrame({"ROE%": [20] * 5})
        text = io.StringIO()
        with patch.object(sys, "argv", ["analyze.py", "600519"]), \
             patch.object(analyze, "ak", object()), patch.object(analyze, "get_name", return_value="Example"), \
             patch.object(analyze, "financial_trend", return_value=trend), \
             patch.object(analyze, "valuation_for_analysis", return_value=snapshot), \
             patch.object(analyze, "latest_price", side_effect=AssertionError("must not mix price dates")), \
             patch.object(analyze.time, "sleep"), redirect_stdout(text):
            analyze.main()
        self.assertIn("2026-10-23", text.getvalue())
        self.assertIn("EPS(估算): 10.00", text.getvalue())


    def test_scoring_constants_are_named_and_total_100(self):
        maximum = (screen.YEARS * screen.ROE_POINTS_EXCELLENT
                   + screen.GROSS_MEAN_POINTS_STRONG + screen.GROSS_SPREAD_POINTS_STABLE
                   + screen.DEBT_POINTS_LOW
                   + screen.YEARS * screen.CASHFLOW_POINTS_PER_YEAR
                   + screen.PE_POINTS_CHEAP + screen.PB_POINTS_CHEAP)
        self.assertEqual(maximum, 100)
        self.assertRegex(screen.SCORING_VERSION, r"^\d{4}-\d{2}-\d{2}$")

    def test_scoring_boundaries_are_explicit(self):
        # Strict comparisons are the documented rule: 15% ROE is "good" (3), not "excellent" (6).
        self.assertEqual(screen.score_roe(pd.Series([15.0, 15.01, 12.0, 12.01])), 3 + 6 + 0 + 3)
        self.assertEqual(screen.score_debt_ratio(pd.Series([39.99])), 15)
        self.assertEqual(screen.score_debt_ratio(pd.Series([40.0])), 8)
        self.assertEqual(screen.score_debt_ratio(pd.Series([65.0])), 0)
        self.assertEqual(screen.score_valuation(0.3, 0.5), 4)
        self.assertEqual(screen.score_valuation(0.29, 0.29), 15)
        self.assertEqual(screen.decision_for(70, []), "review_moat")
        self.assertEqual(screen.decision_for(69, []), "review_weakness")
        self.assertEqual(screen.decision_for(50, []), "review_weakness")
        self.assertEqual(screen.decision_for(49, []), "below_threshold")
        self.assertEqual(screen.decision_for(100, ["data_issue"]), "needs_data")


if __name__ == "__main__":
    unittest.main()
