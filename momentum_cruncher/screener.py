"""End-to-end Minervini SEPA & Trend Template screening pipeline for NSE India."""

from datetime import datetime, timezone
from typing import Callable, Optional
import uuid
import pandas as pd

from .config import DEFAULT_THEMATIC_MAP, FOCUS_THEME_KEYWORDS
from .data_sources import (
    fetch_screener_india,
    scan_tradingview_india,
    verify_yahoo_technicals,
)
from .models import ScanConfig, ScanRunSummary, StockRecord
from .strategy import (
    classify_sepa_grade,
    classify_setup_status,
    compute_entry_stop,
    compute_position_plan,
)


def _safe_float(val) -> Optional[float]:
    if val is None or pd.isna(val):
        return None
    return round(float(val), 2)


def _build_stock_record(row: pd.Series, config: ScanConfig, status: str, reason: str = "") -> StockRecord:
    ticker = str(row["name"])
    theme = DEFAULT_THEMATIC_MAP.get(ticker, "Broader Market Leader")
    is_focus = any(k.lower() in theme.lower() for k in FOCUS_THEME_KEYWORDS)

    price = float(row["price"])
    sma50 = float(row["sma50"])
    swing10 = float(row["swing10"])
    p52h = float(row["pct_from_52h"])

    entry, stop = compute_entry_stop(price, sma50, swing10, p52h)
    plan = compute_position_plan(
        capital=config.capital,
        risk_pct=config.risk_pct,
        max_pos_pct=config.max_pos_pct,
        entry_pivot=entry,
        stop_loss=stop,
    )

    q0_s = _safe_float(row.get("q0_sales"))
    q0_e = _safe_float(row.get("q0_eps"))
    ann_s = _safe_float(row.get("ann_sales"))
    ann_e = _safe_float(row.get("ann_eps"))
    opm_bps = _safe_float(row.get("opm_bps"))
    npm_bps = _safe_float(row.get("npm_bps"))
    roce = _safe_float(row.get("roce"))
    grade, _ = classify_sepa_grade(q0_s, q0_e, ann_s, ann_e, opm_bps, npm_bps, roce)

    setup = classify_setup_status(
        price=price,
        sma50=sma50,
        pct_from_52h=p52h,
        r10_pct=float(row["r10_pct"]),
        vol_ratio=_safe_float(row.get("vol_ratio")),
        tt_score=int(row["tt_score"]),
    )

    return StockRecord(
        ticker=ticker,
        company=str(row.get("description") or ticker),
        focus_theme=theme,
        is_focus_theme=is_focus,
        sector=str(row.get("sector") or ""),
        industry=str(row.get("industry") or ""),
        cap_tier=str(row.get("cap_tier") or ""),
        mcap_cr=round(float(row["mcap_cr"]), 1),
        mcap_rank=int(row.get("mcap_rank") or 0),
        price=price,
        high52=float(row["high52"]),
        low52=float(row["low52"]),
        pct_from_52h=p52h,
        pct_above_52l=float(row["pct_above_52l"]),
        sma50=sma50,
        sma150=float(row["sma150"]),
        sma200=float(row["sma200"]),
        sma200_1m_pct=float(row["sma200_1m_pct"]),
        atr14=float(row["atr14"]),
        atr_pct=float(row["atr_pct"]),
        r10_pct=float(row["r10_pct"]),
        r20_pct=float(row["r20_pct"]),
        high10=float(row["high10"]),
        swing10=swing10,
        swing20=float(row["swing20"]),
        vol_ratio=_safe_float(row.get("vol_ratio")),
        is_vcp_tight=bool(row.get("is_vcp_tight", False)),
        ret3m=float(row["ret3m"]),
        ret6m=float(row["ret6m"]),
        ret1y=float(row["ret1y"]),
        rs3m=float(row["rs3m"]),
        rs6m=float(row["rs6m"]),
        rs1y=float(row["rs1y"]),
        tt_score=int(row["tt_score"]),
        tt1=bool(row["tt1"]),
        tt2=bool(row["tt2"]),
        tt3=bool(row["tt3"]),
        tt4=bool(row["tt4"]),
        tt5=bool(row["tt5"]),
        tt6=bool(row["tt6"]),
        tt7=bool(row["tt7"]),
        tt8=bool(row["tt8"]),
        latest_q=str(row.get("latest_q") or ""),
        q0_sales=q0_s,
        q1_sales=_safe_float(row.get("q1_sales_yoy")),
        q2_sales=_safe_float(row.get("q2_sales_yoy")),
        q0_eps=q0_e,
        q1_eps=_safe_float(row.get("q1_eps_yoy")),
        q2_eps=_safe_float(row.get("q2_eps_yoy")),
        ann_sales=ann_s,
        ann_eps=ann_e,
        ttm_sales=_safe_float(row.get("ttm_sales_yoy")),
        ttm_eps=_safe_float(row.get("ttm_eps_yoy")),
        q0_opm=_safe_float(row.get("q0_opm")),
        opm_bps=opm_bps,
        npm_bps=npm_bps,
        roce=roce,
        roe=_safe_float(row.get("roe") if pd.notna(row.get("roe")) else row.get("return_on_equity")),
        pe=_safe_float(row.get("pe") if pd.notna(row.get("pe")) else row.get("price_earnings_ttm")),
        fii_chg=_safe_float(row.get("fii_chg")),
        dii_chg=_safe_float(row.get("dii_chg")),
        sepa_grade=grade if status == "QUALIFIED" else "Near-Miss",
        setup_status=setup,
        qualification_status=status,
        near_miss_reason=reason,
        entry_pivot=plan.entry_pivot,
        stop_loss=plan.stop_loss,
        stop_dist=plan.stop_dist,
        stop_pct=round(plan.stop_pct * 100.0, 2),
        recommended_shares=plan.recommended_shares,
        position_value=plan.position_value,
        weight_pct=round(plan.weight_pct * 100.0, 2),
        actual_risk_amt=plan.actual_risk_amt,
        breakeven_1r=plan.breakeven_1r,
        target_2r=plan.target_2r,
        target_3r=plan.target_3r,
    )


def run_nse_screener(
    config: ScanConfig,
    progress_cb: Optional[Callable[[str, int, str], None]] = None,
) -> tuple[ScanRunSummary, list[StockRecord]]:
    """Run full TradingView -> Yahoo Finance -> Screener.in SEPA pipeline."""

    def emit(stage: str, pct: int, msg: str):
        if progress_cb:
            progress_cb(stage, pct, msg)

    emit("tradingview", 10, f"Scanning NSE universe (Mcap >= ₹{config.min_mcap_cr:,.0f} Cr)...")
    uni = scan_tradingview_india(config.min_mcap_cr)
    if uni.empty:
        raise RuntimeError("TradingView NSE scan returned 0 rows.")

    cand = uni[
        (uni["close"] > uni["SMA50"] * 0.94)
        & (uni["close"] > uni["SMA200"])
        & (uni["SMA50"] > uni["SMA200"] * 0.96)
        & (uni["pct_from_52h"] >= -28)
        & (uni["pct_above_52l"] >= 23)
        & (
            (
                ((uni["total_revenue_yoy_growth_ttm"] >= 11) | (uni["total_revenue_yoy_growth_fy"] >= 11))
                & ((uni["earnings_per_share_diluted_yoy_growth_ttm"] >= 11) | (uni["earnings_per_share_diluted_yoy_growth_fy"] >= 11))
                & (uni["total_revenue_yoy_growth_fq"] >= 14)
                & (uni["earnings_per_share_diluted_yoy_growth_fq"] >= 15)
            )
            | (
                (uni["total_revenue_yoy_growth_fq"] >= 22)
                & (uni["earnings_per_share_diluted_yoy_growth_fq"] >= 25)
                & ((uni["operating_margin"] >= uni["operating_margin_fy"]) | (uni["net_margin"] >= uni["net_margin_fy"]))
            )
        )
    ].copy()

    emit("yahoo", 35, f"Verifying 2Y daily OHLCV & 8-Point Trend Template for {len(cand)} candidates...")
    yf_df, (b3m, b6m, b1y) = verify_yahoo_technicals(list(cand["name"]))
    merged = cand.merge(yf_df, on="name", how="inner")

    # Separate TT >= min_tt_score vs TT == 6 near-misses
    tt_pass = merged[merged["tt_score"] >= config.min_tt_score].copy()
    tt_near = merged[merged["tt_score"] == config.min_tt_score - 1].copy()

    if config.enrich_screener and not tt_pass.empty:
        enrich_syms = list(tt_pass["name"])[: config.max_screener_stocks]

        def sc_progress(i: int, tot: int, sym: str):
            pct = 55 + int((i / max(tot, 1)) * 30)
            emit("screener", pct, f"Enriching Screener.in fundamentals ({i}/{tot}): {sym}")

        sc_df = fetch_screener_india(enrich_syms, progress_cb=sc_progress)
        merged_all = pd.concat([tt_pass, tt_near], ignore_index=True).merge(sc_df, on="name", how="left")
    else:
        emit("screener", 80, "Computing growth & margin metrics from TradingView fundamentals...")
        merged_all = pd.concat([tt_pass, tt_near], ignore_index=True)

    for col in ("fy_sales_yoy", "fy_eps_yoy", "q0_sales_yoy", "q0_eps_yoy", "q0_opm_chg_bps", "q0_npm_chg_bps"):
        if col not in merged_all.columns:
            merged_all[col] = pd.Series(dtype=float)

    merged_all["ann_sales"] = merged_all["fy_sales_yoy"].fillna(merged_all["total_revenue_yoy_growth_fy"])
    merged_all["ann_eps"] = merged_all["fy_eps_yoy"].fillna(merged_all["earnings_per_share_diluted_yoy_growth_fy"])
    merged_all["q0_sales"] = merged_all["q0_sales_yoy"].fillna(merged_all["total_revenue_yoy_growth_fq"])
    merged_all["q0_eps"] = merged_all["q0_eps_yoy"].fillna(merged_all["earnings_per_share_diluted_yoy_growth_fq"])
    merged_all["opm_bps"] = merged_all["q0_opm_chg_bps"].fillna(
        (merged_all["operating_margin"] - merged_all["operating_margin_fy"]) * 100.0
    )
    merged_all["npm_bps"] = merged_all["q0_npm_chg_bps"].fillna(
        (merged_all["net_margin"] - merged_all["net_margin_fy"]) * 100.0
    )

    emit("grading", 90, "Grading SEPA setups and computing Minervini position sizing...")
    records: list[StockRecord] = []
    for _, row in merged_all.iterrows():
        q0_s = _safe_float(row.get("q0_sales"))
        q0_e = _safe_float(row.get("q0_eps"))
        ann_s = _safe_float(row.get("ann_sales"))
        ann_e = _safe_float(row.get("ann_eps"))
        opm_bps = _safe_float(row.get("opm_bps"))
        npm_bps = _safe_float(row.get("npm_bps"))
        roce = _safe_float(row.get("roce"))
        _, fund_ok = classify_sepa_grade(q0_s, q0_e, ann_s, ann_e, opm_bps, npm_bps, roce)
        tt_ok = int(row["tt_score"]) >= config.min_tt_score

        if tt_ok and fund_ok:
            records.append(_build_stock_record(row, config, "QUALIFIED"))
        else:
            reasons = []
            if not tt_ok:
                reasons.append(f"TT Score {int(row['tt_score'])}/8")
            if not fund_ok:
                reasons.append("Fundamental acceleration/margin threshold")
            records.append(_build_stock_record(row, config, "NEAR_MISS", "; ".join(reasons)))

    # Sort qualified first by RS 6M desc, then near-misses
    records.sort(key=lambda r: (0 if r.qualification_status == "QUALIFIED" else 1, -r.rs6m))

    qual = [r for r in records if r.qualification_status == "QUALIFIED"]
    near = [r for r in records if r.qualification_status != "QUALIFIED"]

    summary = ScanRunSummary(
        run_id=uuid.uuid4().hex[:12],
        created_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        min_mcap_cr=config.min_mcap_cr,
        capital=config.capital,
        risk_pct=config.risk_pct,
        max_pos_pct=config.max_pos_pct,
        universe_count=len(uni),
        candidate_count=len(cand),
        qualified_count=len(qual),
        near_miss_count=len(near),
        avg_rs6m=round(sum(r.rs6m for r in qual) / len(qual), 2) if qual else 0.0,
        avg_r10_pct=round(sum(r.r10_pct for r in qual) / len(qual), 2) if qual else 0.0,
        vcp_tight_count=sum(1 for r in qual if r.is_vcp_tight),
        bench_ret_3m=b3m,
        bench_ret_6m=b6m,
        bench_ret_1y=b1y,
        source_note="Live NSE Scan (TradingView + Yahoo Finance" + (" + Screener.in)" if config.enrich_screener else ")"),
    )
    emit("done", 100, f"Completed: {len(qual)} qualified stocks, {len(near)} near-misses.")
    return summary, records
