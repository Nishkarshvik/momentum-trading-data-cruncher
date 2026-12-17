from pathlib import Path
import tempfile
import unittest
import openpyxl

from momentum_cruncher.excel_export import audit_workbook_formulas, build_excel_workbook
from momentum_cruncher.models import ScanRunSummary, StockRecord


def make_sample_summary() -> ScanRunSummary:
    return ScanRunSummary(
        run_id="testrun01",
        created_at="2026-12-17T09:00:00Z",
        min_mcap_cr=2500.0,
        capital=1_000_000.0,
        risk_pct=0.01,
        max_pos_pct=0.20,
        universe_count=650,
        candidate_count=45,
        qualified_count=1,
        near_miss_count=1,
        avg_rs6m=22.4,
        avg_r10_pct=9.2,
        vcp_tight_count=1,
        bench_ret_3m=3.1,
        bench_ret_6m=7.4,
        bench_ret_1y=14.8,
    )


def make_sample_records() -> list[StockRecord]:
    qual = StockRecord(
        ticker="BEL",
        company="Bharat Electronics Ltd",
        focus_theme="Defense Electronics",
        is_focus_theme=True,
        sector="Industrials",
        industry="Aerospace & Defense",
        cap_tier="Large Cap (Top 100)",
        mcap_cr=220000.0,
        mcap_rank=35,
        price=320.0,
        high52=340.0,
        low52=190.0,
        pct_from_52h=-5.88,
        pct_above_52l=68.42,
        sma50=305.0,
        sma150=280.0,
        sma200=260.0,
        sma200_1m_pct=2.1,
        atr14=7.5,
        atr_pct=2.34,
        r10_pct=9.2,
        r20_pct=14.5,
        high10=325.0,
        swing10=298.0,
        swing20=290.0,
        vol_ratio=0.74,
        is_vcp_tight=True,
        ret3m=12.0,
        ret6m=29.8,
        ret1y=55.0,
        rs3m=8.9,
        rs6m=22.4,
        rs1y=40.2,
        tt_score=8,
        tt1=True, tt2=True, tt3=True, tt4=True, tt5=True, tt6=True, tt7=True, tt8=True,
        latest_q="Sep 2026",
        q0_sales=28.5,
        q0_eps=34.0,
        ann_sales=18.2,
        ann_eps=24.5,
        opm_bps=180.0,
        sepa_grade="Strict Core",
        setup_status="VCP Tight Pivot",
        qualification_status="QUALIFIED",
        entry_pivot=323.0,
        stop_loss=295.0,
        stop_dist=28.0,
        stop_pct=8.67,
        recommended_shares=357,
        position_value=115311.0,
        weight_pct=11.53,
        actual_risk_amt=9996.0,
        breakeven_1r=351.0,
        target_2r=379.0,
        target_3r=407.0,
    )
    near = qual.model_copy(
        update={
            "ticker": "PARAS",
            "company": "Paras Defence",
            "tt_score": 6,
            "tt5": False,
            "tt7": False,
            "is_vcp_tight": False,
            "qualification_status": "NEAR_MISS",
            "sepa_grade": "Near-Miss",
            "near_miss_reason": "TT Score 6/8",
        }
    )
    return [qual, near]


class TestExcelExport(unittest.TestCase):
    def test_six_tab_workbook_and_formula_audit(self):
        summary = make_sample_summary()
        records = make_sample_records()
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir) / "test_minervini.xlsx"
            built = build_excel_workbook(summary, records, out_path)
            self.assertTrue(built.exists())
            audit_workbook_formulas(built)

            wb = openpyxl.load_workbook(built, data_only=False)
            self.assertEqual(len(wb.sheetnames), 6)
            self.assertEqual(wb.sheetnames[0], "Dashboard & Summary")
            self.assertIn("All Qualified (1)", wb.sheetnames)
            self.assertIn("Risk & Trade Plan (1)", wb.sheetnames)
            self.assertEqual(wb["Risk & Trade Plan (1)"]["B4"].value, 1_000_000.0)


if __name__ == "__main__":
    unittest.main()
