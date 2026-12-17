"""Pydantic data models for Momentum Trading Data Cruncher."""

from typing import Optional
from pydantic import BaseModel, Field


class ScanConfig(BaseModel):
    """Parameters controlling an NSE Minervini SEPA scan."""

    min_mcap_cr: float = Field(default=2500.0, ge=100.0, le=500000.0)
    capital: float = Field(default=1_000_000.0, gt=0)
    risk_pct: float = Field(default=0.01, gt=0, le=0.10)
    max_pos_pct: float = Field(default=0.20, gt=0, le=1.0)
    min_tt_score: int = Field(default=7, ge=5, le=8)
    enrich_screener: bool = Field(default=True)
    max_screener_stocks: int = Field(default=120, ge=1, le=500)


class TradePlanInput(BaseModel):
    """Inputs for simulating position sizing and risk targets."""

    capital: float = Field(default=1_000_000.0, gt=0)
    risk_pct: float = Field(default=0.01, gt=0, le=0.10)
    max_pos_pct: float = Field(default=0.20, gt=0, le=1.0)
    entry_pivot: float = Field(..., gt=0)
    stop_loss: float = Field(..., gt=0)


class TradePlanOutput(BaseModel):
    """Calculated Minervini position sizing and R-multiple targets."""

    entry_pivot: float
    stop_loss: float
    stop_dist: float
    stop_pct: float
    max_risk_amt: float
    risk_shares: int
    cap_shares: int
    recommended_shares: int
    position_value: float
    weight_pct: float
    actual_risk_amt: float
    breakeven_1r: float
    target_2r: float
    target_3r: float


class StockRecord(BaseModel):
    """Full technical, fundamental, and trade-plan record for a stock."""

    ticker: str
    company: str
    focus_theme: str
    is_focus_theme: bool = False
    sector: str = ""
    industry: str = ""
    cap_tier: str = ""
    mcap_cr: float
    mcap_rank: int = 0
    price: float
    high52: float
    low52: float
    pct_from_52h: float
    pct_above_52l: float
    sma50: float
    sma150: float
    sma200: float
    sma200_1m_pct: float
    atr14: float
    atr_pct: float
    r10_pct: float
    r20_pct: float
    high10: float
    swing10: float
    swing20: float
    vol_ratio: Optional[float] = None
    is_vcp_tight: bool = False
    ret3m: float
    ret6m: float
    ret1y: float
    rs3m: float
    rs6m: float
    rs1y: float
    tt_score: int
    tt1: bool
    tt2: bool
    tt3: bool
    tt4: bool
    tt5: bool
    tt6: bool
    tt7: bool
    tt8: bool
    latest_q: str = ""
    q0_sales: Optional[float] = None
    q1_sales: Optional[float] = None
    q2_sales: Optional[float] = None
    q0_eps: Optional[float] = None
    q1_eps: Optional[float] = None
    q2_eps: Optional[float] = None
    ann_sales: Optional[float] = None
    ann_eps: Optional[float] = None
    ttm_sales: Optional[float] = None
    ttm_eps: Optional[float] = None
    q0_opm: Optional[float] = None
    opm_bps: Optional[float] = None
    npm_bps: Optional[float] = None
    roce: Optional[float] = None
    roe: Optional[float] = None
    pe: Optional[float] = None
    fii_chg: Optional[float] = None
    dii_chg: Optional[float] = None
    sepa_grade: str = "Qualified"
    setup_status: str = ""
    qualification_status: str = "QUALIFIED"
    near_miss_reason: str = ""
    entry_pivot: float = 0.0
    stop_loss: float = 0.0
    stop_dist: float = 0.0
    stop_pct: float = 0.0
    recommended_shares: int = 0
    position_value: float = 0.0
    weight_pct: float = 0.0
    actual_risk_amt: float = 0.0
    breakeven_1r: float = 0.0
    target_2r: float = 0.0
    target_3r: float = 0.0


class ScanRunSummary(BaseModel):
    """Metadata and aggregate stats for a completed scan run."""

    run_id: str
    created_at: str
    min_mcap_cr: float
    capital: float
    risk_pct: float
    max_pos_pct: float
    universe_count: int
    candidate_count: int
    qualified_count: int
    near_miss_count: int
    avg_rs6m: float
    avg_r10_pct: float
    vcp_tight_count: int
    bench_ret_3m: float = 0.0
    bench_ret_6m: float = 0.0
    bench_ret_1y: float = 0.0
    source_note: str = "Live NSE Scan"


class ScanJobStatus(BaseModel):
    """Status of an asynchronous background scan job."""

    job_id: str
    status: str  # pending, running, completed, failed
    stage: str
    progress_pct: int
    message: str
    run_id: Optional[str] = None
    error: Optional[str] = None
