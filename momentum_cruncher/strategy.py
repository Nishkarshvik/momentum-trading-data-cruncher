"""Mark Minervini SEPA, 8-Point Trend Template, VCP, and Position Sizing calculations."""

import math
from typing import Optional
import numpy as np
import pandas as pd

from .models import TradePlanOutput


def round_nse_price(val: float) -> float:
    """Round prices to clean NSE tick/order increments."""
    if val >= 5000:
        return round(val / 10.0) * 10.0
    if val >= 1000:
        return round(val / 5.0) * 5.0
    if val >= 200:
        return round(val, 0)
    return round(val, 2)


def compute_technicals_from_ohlcv(
    hist: pd.DataFrame,
    bench_3m: float,
    bench_6m: float,
    bench_1y: float,
) -> Optional[dict]:
    """Compute 50/150/200-DMA, 8-Point Trend Template, VCP tightness, ATR%, and RS."""
    df = hist[["close", "high", "low", "volume"]].dropna()
    if len(df) < 220:
        return None

    c = df["close"].astype(float)
    h = df["high"].astype(float)
    low = df["low"].astype(float)
    v = df["volume"].astype(float)

    sma50 = float(c.rolling(50).mean().iloc[-1])
    sma150 = float(c.rolling(150).mean().iloc[-1])
    sma200_s = c.rolling(200).mean()
    sma200 = float(sma200_s.iloc[-1])
    sma200_1m = float(sma200_s.iloc[-22])
    price = float(c.iloc[-1])

    lookback = min(252, len(df))
    high52 = float(h.iloc[-lookback:].max())
    low52 = float(low.iloc[-lookback:].min())
    p52h = (price / high52 - 1.0) * 100.0 if high52 > 0 else 0.0
    p52l = (price / low52 - 1.0) * 100.0 if low52 > 0 else 0.0

    tr = pd.concat(
        [
            h - low,
            (h - c.shift(1)).abs(),
            (low - c.shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    atr14 = float(tr.rolling(14).mean().iloc[-1])
    atr_pct = (atr14 / price * 100.0) if price > 0 else 0.0

    low10 = float(low.iloc[-10:].min())
    low20 = float(low.iloc[-20:].min())
    high10 = float(h.iloc[-10:].max())
    high20 = float(h.iloc[-20:].max())
    r10 = (high10 / low10 - 1.0) * 100.0 if low10 > 0 else 0.0
    r20 = (high20 / low20 - 1.0) * 100.0 if low20 > 0 else 0.0

    vol50 = float(v.iloc[-50:].mean())
    vol5 = float(v.iloc[-5:].mean())
    vol_ratio = round(vol5 / vol50, 2) if vol50 > 0 else None

    idx_3m = min(64, len(c))
    idx_6m = min(127, len(c))
    idx_1y = min(252, len(c))
    ret3m = (price / float(c.iloc[-idx_3m]) - 1.0) * 100.0
    ret6m = (price / float(c.iloc[-idx_6m]) - 1.0) * 100.0
    ret1y = (price / float(c.iloc[-idx_1y]) - 1.0) * 100.0

    rs3m = ret3m - bench_3m
    rs6m = ret6m - bench_6m
    rs1y = ret1y - bench_1y

    flags = [
        (price > sma150) and (price > sma200),
        sma150 > sma200,
        sma200 > sma200_1m,
        (sma50 > sma150) and (sma50 > sma200),
        price > sma50,
        p52l >= 30.0,
        p52h >= -25.0,
        (rs6m > 0.0) or (rs1y > 0.0),
    ]
    is_vcp_tight = (r10 <= 15.0) and (vol_ratio is not None and vol_ratio < 0.85)

    return {
        "price": round(price, 2),
        "high52": round(high52, 2),
        "low52": round(low52, 2),
        "sma50": round(sma50, 2),
        "sma150": round(sma150, 2),
        "sma200": round(sma200, 2),
        "sma200_1m_pct": round((sma200 / sma200_1m - 1.0) * 100.0, 2) if sma200_1m > 0 else 0.0,
        "pct_from_52h": round(p52h, 2),
        "pct_above_52l": round(p52l, 2),
        "atr14": round(atr14, 2),
        "atr_pct": round(atr_pct, 2),
        "r10_pct": round(r10, 2),
        "r20_pct": round(r20, 2),
        "high10": round(high10, 2),
        "swing10": round(low10, 2),
        "swing20": round(low20, 2),
        "vol_ratio": vol_ratio,
        "is_vcp_tight": is_vcp_tight,
        "ret3m": round(ret3m, 2),
        "ret6m": round(ret6m, 2),
        "ret1y": round(ret1y, 2),
        "rs3m": round(rs3m, 2),
        "rs6m": round(rs6m, 2),
        "rs1y": round(rs1y, 2),
        "tt_score": sum(flags),
        "tt1": flags[0],
        "tt2": flags[1],
        "tt3": flags[2],
        "tt4": flags[3],
        "tt5": flags[4],
        "tt6": flags[5],
        "tt7": flags[6],
        "tt8": flags[7],
    }


def classify_sepa_grade(
    q0_sales: Optional[float],
    q0_eps: Optional[float],
    ann_sales: Optional[float],
    ann_eps: Optional[float],
    opm_bps: Optional[float],
    npm_bps: Optional[float],
    roce: Optional[float] = None,
) -> tuple[str, bool]:
    """Classify stock into Strict Core, Flexible Core, Hyper-Quarter, or Unqualified."""
    q0s = q0_sales if q0_sales is not None and not np.isnan(q0_sales) else None
    q0e = q0_eps if q0_eps is not None and not np.isnan(q0_eps) else None
    anns = ann_sales if ann_sales is not None and not np.isnan(ann_sales) else None
    anne = ann_eps if ann_eps is not None and not np.isnan(ann_eps) else None
    opm = opm_bps if opm_bps is not None and not np.isnan(opm_bps) else None
    npm = npm_bps if npm_bps is not None and not np.isnan(npm_bps) else None

    if q0s is None or q0e is None:
        return "Unqualified", False

    margin_positive = (opm is not None and opm > 0) or (npm is not None and npm > 0)
    margin_floor = (opm is not None and opm >= -150) or (npm is not None and npm >= -150) or (
        opm is None and npm is None
    )

    if (
        anns is not None
        and anne is not None
        and anns >= 15
        and anne >= 15
        and q0s >= 25
        and q0e >= 25
        and margin_positive
    ):
        return "Strict Core", True

    if (
        anns is not None
        and anne is not None
        and anns >= 11
        and anne >= 11
        and q0s >= 14
        and q0e >= 15
        and (margin_positive or (roce is not None and roce >= 15))
    ):
        return "Flexible Core", True

    if q0s >= 22 and q0e >= 25 and margin_floor:
        return "Hyper-Quarter", True

    if q0s >= 14 and q0e >= 15 and margin_floor:
        return "Flexible Core", True

    return "Unqualified", False


def classify_setup_status(
    price: float,
    sma50: float,
    pct_from_52h: float,
    r10_pct: float,
    vol_ratio: Optional[float],
    tt_score: int,
) -> str:
    """Assign an actionable Stage 2 setup label."""
    if tt_score < 7:
        return "Near-Miss Watchlist"
    if price < sma50:
        return "Reclaiming 50-DMA Pivot"
    dist_50 = (price / sma50 - 1.0) * 100.0 if sma50 > 0 else 0.0
    if r10_pct <= 15.0 and (vol_ratio is not None and vol_ratio < 0.85) and pct_from_52h >= -10.0:
        return "VCP Tight Pivot"
    if dist_50 > 15.0:
        return "Extended (>15% vs 50-DMA)"
    if pct_from_52h >= -5.0:
        return "52W High Breakout Zone"
    return "Stage 2 Uptrend"


def compute_entry_stop(price: float, sma50: float, swing10: float, pct_from_52h: float) -> tuple[float, float]:
    """Calculate Minervini pivot entry price and technical stop-loss floored at <=7.8%."""
    if price < sma50:
        entry = round_nse_price(max(price, sma50) * 1.01)
    else:
        entry = round_nse_price(price * (1.005 if pct_from_52h >= -5.0 else 1.01))
    if entry <= price:
        entry = round_nse_price(price * 1.01)

    raw_stop = max(min(swing10 * 0.99, sma50 * 0.985), entry * 0.922)
    stop = round_nse_price(raw_stop)
    if stop >= entry * 0.965:
        stop = round_nse_price(entry * 0.935)
    if stop >= entry:
        stop = round(entry * 0.935, 2)
    return entry, stop


def compute_position_plan(
    capital: float,
    risk_pct: float,
    max_pos_pct: float,
    entry_pivot: float,
    stop_loss: float,
) -> TradePlanOutput:
    """Compute exact risk-capped and weight-capped share sizing and R-multiple targets."""
    stop_dist = max(round(entry_pivot - stop_loss, 2), 0.01)
    stop_pct = round(stop_dist / entry_pivot, 4)
    max_risk_amt = round(capital * risk_pct, 2)

    risk_shares = int(math.floor(max_risk_amt / stop_dist))
    cap_shares = int(math.floor((capital * max_pos_pct) / entry_pivot))
    rec_shares = max(0, min(risk_shares, cap_shares))

    pos_val = round(rec_shares * entry_pivot, 2)
    weight_pct = round(pos_val / capital, 4) if capital > 0 else 0.0
    actual_risk = round(rec_shares * stop_dist, 2)

    return TradePlanOutput(
        entry_pivot=round(entry_pivot, 2),
        stop_loss=round(stop_loss, 2),
        stop_dist=stop_dist,
        stop_pct=stop_pct,
        max_risk_amt=max_risk_amt,
        risk_shares=risk_shares,
        cap_shares=cap_shares,
        recommended_shares=rec_shares,
        position_value=pos_val,
        weight_pct=weight_pct,
        actual_risk_amt=actual_risk,
        breakeven_1r=round(entry_pivot + stop_dist, 2),
        target_2r=round(entry_pivot + 2.0 * stop_dist, 2),
        target_3r=round(entry_pivot + 3.0 * stop_dist, 2),
    )
