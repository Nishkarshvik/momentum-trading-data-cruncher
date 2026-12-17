import unittest
import numpy as np
import pandas as pd

from momentum_cruncher.strategy import (
    classify_sepa_grade,
    classify_setup_status,
    compute_entry_stop,
    compute_position_plan,
    compute_technicals_from_ohlcv,
)


class TestStrategyCalculations(unittest.TestCase):
    def _make_uptrend_df(self, n: int = 270) -> pd.DataFrame:
        closes = np.linspace(100.0, 260.0, n)
        # Tight consolidation over last 10 bars with lower volume
        closes[-10:] = np.linspace(255.0, 260.0, 10)
        highs = closes * 1.01
        lows = closes * 0.99
        vols = np.full(n, 1_000_000.0)
        vols[-5:] = 600_000.0  # 0.60x dry-up ratio
        return pd.DataFrame(
            {
                "open": closes * 0.998,
                "high": highs,
                "low": lows,
                "close": closes,
                "volume": vols,
            }
        )

    def test_stage2_uptrend_passes_all_8_tt_and_vcp(self):
        df = self._make_uptrend_df()
        tech = compute_technicals_from_ohlcv(df, bench_3m=4.0, bench_6m=8.0, bench_1y=15.0)
        self.assertIsNotNone(tech)
        self.assertEqual(tech["tt_score"], 8)
        self.assertTrue(all(tech[f"tt{i}"] for i in range(1, 9)))
        self.assertLessEqual(tech["r10_pct"], 15.0)
        self.assertLess(tech["vol_ratio"], 0.85)
        self.assertTrue(tech["is_vcp_tight"])

    def test_downtrend_fails_trend_template(self):
        n = 270
        closes = np.linspace(300.0, 120.0, n)
        df = pd.DataFrame(
            {
                "open": closes,
                "high": closes * 1.01,
                "low": closes * 0.99,
                "close": closes,
                "volume": np.full(n, 500_000.0),
            }
        )
        tech = compute_technicals_from_ohlcv(df, bench_3m=5.0, bench_6m=10.0, bench_1y=18.0)
        self.assertIsNotNone(tech)
        self.assertLess(tech["tt_score"], 4)
        self.assertFalse(tech["tt1"])
        self.assertFalse(tech["tt3"])

    def test_sepa_grade_tiers(self):
        grade, ok = classify_sepa_grade(30, 35, 20, 22, 120, 80)
        self.assertEqual(grade, "Strict Core")
        self.assertTrue(ok)

        grade_flex, ok_flex = classify_sepa_grade(16, 18, 12, 12, 40, 10)
        self.assertEqual(grade_flex, "Flexible Core")
        self.assertTrue(ok_flex)

        grade_hq, ok_hq = classify_sepa_grade(25, 28, 5, 6, -50, -20)
        self.assertEqual(grade_hq, "Hyper-Quarter")
        self.assertTrue(ok_hq)

        grade_fail, ok_fail = classify_sepa_grade(5, 8, 5, 5, -300, -300)
        self.assertEqual(grade_fail, "Unqualified")
        self.assertFalse(ok_fail)

    def test_entry_stop_and_position_sizing(self):
        entry, stop = compute_entry_stop(price=1000.0, sma50=950.0, swing10=940.0, pct_from_52h=-3.0)
        self.assertGreater(entry, 1000.0)
        self.assertLess(stop, entry)
        self.assertGreaterEqual(stop, entry * 0.922 - 5.0)

        plan = compute_position_plan(
            capital=1_000_000.0,
            risk_pct=0.01,
            max_pos_pct=0.20,
            entry_pivot=1000.0,
            stop_loss=935.0,
        )
        # stop_dist = 65 -> risk_shares = int(10000/65) = 153; cap_shares = int(200000/1000) = 200
        self.assertEqual(plan.risk_shares, 153)
        self.assertEqual(plan.cap_shares, 200)
        self.assertEqual(plan.recommended_shares, 153)
        self.assertLessEqual(plan.actual_risk_amt, 10_000.0)
        self.assertEqual(plan.breakeven_1r, 1065.0)
        self.assertEqual(plan.target_2r, 1130.0)
        self.assertEqual(plan.target_3r, 1195.0)

    def test_setup_classification(self):
        self.assertEqual(
            classify_setup_status(1000, 960, -4.0, 8.0, 0.72, 8),
            "VCP Tight Pivot",
        )
        self.assertEqual(
            classify_setup_status(1200, 950, -1.0, 18.0, 1.1, 8),
            "Extended (>15% vs 50-DMA)",
        )


if __name__ == "__main__":
    unittest.main()
