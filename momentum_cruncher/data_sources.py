"""Data connectors for TradingView India Scanner, Yahoo Finance OHLCV, and Screener.in."""

from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import re
import time
from typing import Callable, Optional
import pandas as pd
import requests

from .config import DEFAULT_HEADERS, classify_nse_cap_tier
from .strategy import compute_technicals_from_ohlcv


class ScreenerParser(HTMLParser):
    """Lightweight HTML table and ratio parser for Screener.in company pages."""

    def __init__(self):
        super().__init__()
        self.section = None
        self.in_table = False
        self.in_thead = False
        self.in_tbody = False
        self.in_tr = False
        self.in_cell = False
        self.cur_cell: list[str] = []
        self.cur_row: list[str] = []
        self.tables: dict[str, tuple[list[str], list[list[str]]]] = {}
        self.cur_headers: list[str] = []
        self.cur_rows: list[list[str]] = []
        self.in_top_ratios = False
        self.in_li = False
        self.in_name = False
        self.in_number = False
        self.cur_ratio_name = ""
        self.cur_ratio_num = ""
        self.ratios: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        cls = d.get("class", "")
        tid = d.get("id", "")
        if tag == "ul" and tid == "top-ratios":
            self.in_top_ratios = True
        elif self.in_top_ratios and tag == "li":
            self.in_li = True
            self.cur_ratio_name = ""
            self.cur_ratio_num = ""
        elif self.in_li and tag == "span" and "name" in cls:
            self.in_name = True
        elif self.in_li and tag == "span" and "number" in cls:
            self.in_number = True
        elif tag == "section" and tid in ("quarters", "profit-loss", "shareholding"):
            self.section = tid
        elif self.section and tag == "table" and "data-table" in cls:
            self.in_table = True
            self.cur_headers = []
            self.cur_rows = []
        elif self.in_table and tag == "thead":
            self.in_thead = True
        elif self.in_table and tag == "tbody":
            self.in_tbody = True
        elif self.in_table and tag == "tr":
            self.in_tr = True
            self.cur_row = []
        elif self.in_tr and tag in ("th", "td"):
            self.in_cell = True
            self.cur_cell = []

    def handle_endtag(self, tag):
        if tag == "ul" and self.in_top_ratios:
            self.in_top_ratios = False
        elif self.in_top_ratios and tag == "li":
            if self.cur_ratio_name.strip():
                self.ratios[self.cur_ratio_name.strip()] = self.cur_ratio_num.strip()
            self.in_li = False
        elif tag == "span" and self.in_name:
            self.in_name = False
        elif tag == "span" and self.in_number:
            self.in_number = False
        elif tag == "section" and self.section:
            self.section = None
        elif tag == "table" and self.in_table:
            self.tables[self.section] = (self.cur_headers, self.cur_rows)
            self.in_table = False
        elif tag == "thead" and self.in_thead:
            self.in_thead = False
        elif tag == "tbody" and self.in_tbody:
            self.in_tbody = False
        elif tag == "tr" and self.in_tr:
            if self.in_thead and self.cur_row:
                self.cur_headers = self.cur_row
            elif self.in_tbody and self.cur_row:
                self.cur_rows.append(self.cur_row)
            self.in_tr = False
        elif tag in ("th", "td") and self.in_cell:
            self.cur_row.append("".join(self.cur_cell).strip())
            self.in_cell = False

    def handle_data(self, data):
        if self.in_name:
            self.cur_ratio_name += data
        elif self.in_number:
            self.cur_ratio_num += data
        elif self.in_cell:
            self.cur_cell.append(data)


def to_num(val) -> Optional[float]:
    """Convert Screener numeric text to float, returning None if unparseable."""
    try:
        cleaned = str(val).replace(",", "").replace("%", "").strip()
        return float(cleaned) if cleaned else None
    except Exception:
        return None


def parse_screener_html(html: str) -> tuple[dict[str, str], dict[str, tuple[list[str], dict[str, list[str]]]]]:
    """Parse Screener.in HTML into top ratios and quarterly/P&L/shareholding maps."""
    parser = ScreenerParser()
    parser.feed(html)
    out: dict[str, tuple[list[str], dict[str, list[str]]]] = {}
    for key, (hdrs, rows) in parser.tables.items():
        rmap: dict[str, list[str]] = {}
        for row in rows:
            if not row:
                continue
            rname = re.sub(r"\s*\+$", "", row[0]).strip()
            rmap[rname] = [c.replace(",", "").replace("%", "").strip() for c in row[1:]]
        out[key] = (hdrs[1:], rmap)
    return parser.ratios, out


def extract_screener_metrics(sym: str, ratios: dict[str, str], tables: dict) -> dict:
    """Compute YoY growth, acceleration, margin expansion (bps), and institutional flow deltas."""
    rec: dict = {
        "name": sym,
        "roce": to_num(ratios.get("ROCE", "")),
        "roe": to_num(ratios.get("ROE", "")),
        "pe": to_num(ratios.get("Stock P/E", "")),
    }
    if "quarters" in tables:
        qh, qr = tables["quarters"]
        rec["latest_q"] = qh[-1].split("\n")[0].strip() if qh else ""
        sales = qr.get("Sales") or qr.get("Revenue") or []
        opm = qr.get("OPM %") or []
        np_r = qr.get("Net Profit") or []
        eps = qr.get("EPS in Rs") or []

        def yoy(arr: list[str], idx: int) -> Optional[float]:
            if len(arr) >= abs(idx - 4):
                v1, v0 = to_num(arr[idx]), to_num(arr[idx - 4])
                if v1 is not None and v0 is not None and v0 > 0:
                    return round((v1 / v0 - 1.0) * 100.0, 1)
            return None

        rec["q0_sales_yoy"] = yoy(sales, -1)
        rec["q1_sales_yoy"] = yoy(sales, -2)
        rec["q2_sales_yoy"] = yoy(sales, -3)
        rec["q0_eps_yoy"] = yoy(eps, -1)
        rec["q1_eps_yoy"] = yoy(eps, -2)
        rec["q2_eps_yoy"] = yoy(eps, -3)
        rec["q0_opm"] = to_num(opm[-1]) if len(opm) >= 1 else None
        q_yoy_opm = to_num(opm[-5]) if len(opm) >= 5 else None
        if rec["q0_opm"] is not None and q_yoy_opm is not None:
            rec["q0_opm_chg_bps"] = round((rec["q0_opm"] - q_yoy_opm) * 100.0, 0)

        q0_np = to_num(np_r[-1]) if np_r else None
        q0_s = to_num(sales[-1]) if sales else None
        qy_np = to_num(np_r[-5]) if len(np_r) >= 5 else None
        qy_s = to_num(sales[-5]) if len(sales) >= 5 else None
        if q0_np is not None and q0_s and qy_np is not None and qy_s:
            rec["q0_npm_chg_bps"] = round((q0_np / q0_s - qy_np / qy_s) * 10000.0, 0)

    if "profit-loss" in tables:
        ph, pr = tables["profit-loss"]
        ps = pr.get("Sales") or pr.get("Revenue") or []
        pe = pr.get("EPS in Rs") or []
        if len(ps) >= 2:
            s1, s0 = to_num(ps[-1]), to_num(ps[-2])
            rec["ttm_sales_yoy"] = round((s1 / s0 - 1.0) * 100.0, 1) if (s1 and s0 and s0 > 0) else None
            if ph and ph[-1] == "TTM" and len(ps) >= 3:
                sf1, sf0 = to_num(ps[-2]), to_num(ps[-3])
                rec["fy_sales_yoy"] = round((sf1 / sf0 - 1.0) * 100.0, 1) if (sf1 and sf0 and sf0 > 0) else None
        if len(pe) >= 2:
            e1, e0 = to_num(pe[-1]), to_num(pe[-2])
            rec["ttm_eps_yoy"] = round((e1 / e0 - 1.0) * 100.0, 1) if (e1 and e0 and e0 > 0) else None
            if ph and ph[-1] == "TTM" and len(pe) >= 3:
                ef1, ef0 = to_num(pe[-2]), to_num(pe[-3])
                rec["fy_eps_yoy"] = round((ef1 / ef0 - 1.0) * 100.0, 1) if (ef1 and ef0 and ef0 > 0) else None

    if "shareholding" in tables:
        _, sr = tables["shareholding"]
        fii = sr.get("FIIs") or []
        dii = sr.get("DIIs") or []
        if len(fii) >= 2 and to_num(fii[-1]) is not None and to_num(fii[-2]) is not None:
            rec["fii_chg"] = round(to_num(fii[-1]) - to_num(fii[-2]), 2)
        if len(dii) >= 2 and to_num(dii[-1]) is not None and to_num(dii[-2]) is not None:
            rec["dii_chg"] = round(to_num(dii[-1]) - to_num(dii[-2]), 2)

    return rec


def scan_tradingview_india(
    min_mcap_cr: float = 2500.0,
    session: Optional[requests.Session] = None,
) -> pd.DataFrame:
    """Fetch primary NSE equity universe from TradingView Scanner API."""
    client = session or requests.Session()
    cols = [
        "name", "description", "sector", "industry", "close", "market_cap_basic",
        "SMA50", "SMA100", "SMA200", "price_52_week_high", "price_52_week_low",
        "Perf.W", "Perf.1M", "Perf.3M", "Perf.6M", "Perf.Y", "RSI", "volume",
        "average_volume_30d_calc", "total_revenue_yoy_growth_ttm",
        "total_revenue_yoy_growth_fy", "total_revenue_yoy_growth_fq",
        "earnings_per_share_diluted_yoy_growth_ttm",
        "earnings_per_share_diluted_yoy_growth_fy",
        "earnings_per_share_diluted_yoy_growth_fq",
        "operating_margin", "operating_margin_fy", "net_margin", "net_margin_fy",
        "return_on_equity", "debt_to_equity", "price_earnings_ttm",
    ]
    filters = [
        {"left": "type", "operation": "equal", "right": "stock"},
        {"left": "is_primary", "operation": "equal", "right": True},
        {"left": "exchange", "operation": "equal", "right": "NSE"},
        {"left": "market_cap_basic", "operation": "greater", "right": min_mcap_cr * 1e7},
    ]

    all_rows = []
    for start in range(0, 3000, 200):
        payload = {
            "filter": filters,
            "options": {"lang": "en"},
            "sort": {"sortBy": "market_cap_basic", "sortOrder": "desc"},
            "range": [start, start + 200],
            "columns": cols,
        }
        resp = client.post(
            "https://scanner.tradingview.com/india/scan",
            json=payload,
            headers=DEFAULT_HEADERS,
            timeout=20,
        )
        resp.raise_for_status()
        batch = resp.json().get("data", [])
        if not batch:
            break
        for item in batch:
            all_rows.append(dict(zip(cols, item["d"])))
        if len(batch) < 200:
            break

    df = pd.DataFrame(all_rows)
    if df.empty:
        return df

    df["mcap_cr"] = df["market_cap_basic"] / 1e7
    df["pct_from_52h"] = (df["close"] / df["price_52_week_high"] - 1.0) * 100.0
    df["pct_above_52l"] = (df["close"] / df["price_52_week_low"] - 1.0) * 100.0
    df = df.sort_values("mcap_cr", ascending=False).reset_index(drop=True)
    df["mcap_rank"] = df.index + 1
    df["cap_tier"] = df.apply(lambda r: classify_nse_cap_tier(int(r["mcap_rank"]), float(r["mcap_cr"])), axis=1)
    return df


def fetch_benchmark_returns(session: Optional[requests.Session] = None) -> tuple[float, float, float]:
    """Fetch Nifty 50 (^NSEI) 3M, 6M, and 1Y returns from Yahoo Finance."""
    client = session or requests.Session()
    rb = client.get(
        "https://query1.finance.yahoo.com/v8/finance/chart/%5ENSEI?range=2y&interval=1d",
        headers=DEFAULT_HEADERS,
        timeout=15,
    )
    rb.raise_for_status()
    bc = pd.Series(rb.json()["chart"]["result"][0]["indicators"]["quote"][0]["close"]).dropna().values
    b3m = (bc[-1] / bc[-min(64, len(bc))] - 1.0) * 100.0
    b6m = (bc[-1] / bc[-min(127, len(bc))] - 1.0) * 100.0
    b1y = (bc[-1] / bc[-min(252, len(bc))] - 1.0) * 100.0
    return round(float(b3m), 2), round(float(b6m), 2), round(float(b1y), 2)


def fetch_yahoo_ohlcv_df(ticker: str, range_str: str = "2y", session: Optional[requests.Session] = None) -> Optional[pd.DataFrame]:
    """Fetch daily OHLCV dataframe for an NSE ticker (or index symbol) from Yahoo Finance."""
    client = session or requests.Session()
    yf_sym = ticker if ticker.startswith("^") else f"{ticker}.NS"
    resp = client.get(
        f"https://query1.finance.yahoo.com/v8/finance/chart/{yf_sym}?range={range_str}&interval=1d",
        headers=DEFAULT_HEADERS,
        timeout=12,
    )
    if resp.status_code != 200:
        return None
    result = resp.json().get("chart", {}).get("result")
    if not result:
        return None
    res0 = result[0]
    ts = res0.get("timestamp", [])
    q = res0["indicators"]["quote"][0]
    df = pd.DataFrame(
        {
            "timestamp": ts,
            "open": q.get("open", []),
            "high": q.get("high", []),
            "low": q.get("low", []),
            "close": q.get("close", []),
            "volume": q.get("volume", []),
        }
    ).dropna()
    if df.empty:
        return None
    df["date"] = pd.to_datetime(df["timestamp"], unit="s").dt.strftime("%Y-%m-%d")
    return df


def verify_yahoo_technicals(
    syms: list[str],
    bench_returns: Optional[tuple[float, float, float]] = None,
    max_workers: int = 10,
) -> tuple[pd.DataFrame, tuple[float, float, float]]:
    """Compute exact 2Y OHLCV SMAs, 8-point Trend Template, VCP, ATR, and RS vs Nifty 50."""
    b3m, b6m, b1y = bench_returns or fetch_benchmark_returns()

    def fetch_one(sym: str) -> Optional[dict]:
        try:
            hist = fetch_yahoo_ohlcv_df(sym, range_str="2y")
            if hist is None:
                return None
            tech = compute_technicals_from_ohlcv(hist, b3m, b6m, b1y)
            if tech is None:
                return None
            tech["name"] = sym
            return tech
        except Exception:
            return None

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        rows = [r for r in pool.map(fetch_one, syms) if r is not None]
    return pd.DataFrame(rows), (b3m, b6m, b1y)


def fetch_yahoo_chart_series(ticker: str, days: int = 260) -> dict:
    """Return daily OHLCV + SMA50/150/200 + EMA21 series for charting in the UI."""
    df = fetch_yahoo_ohlcv_df(ticker, range_str="2y")
    if df is None or len(df) < 50:
        raise ValueError(f"Insufficient Yahoo Finance history for {ticker}")

    c = df["close"].astype(float)
    df["sma50"] = c.rolling(50).mean().round(2)
    df["sma150"] = c.rolling(150).mean().round(2)
    df["sma200"] = c.rolling(200).mean().round(2)
    df["ema21"] = c.ewm(span=21, adjust=False).mean().round(2)

    tail = df.iloc[-days:].copy()
    records = []
    for _, row in tail.iterrows():
        records.append(
            {
                "date": row["date"],
                "open": round(float(row["open"]), 2),
                "high": round(float(row["high"]), 2),
                "low": round(float(row["low"]), 2),
                "close": round(float(row["close"]), 2),
                "volume": int(row["volume"]),
                "sma50": None if pd.isna(row["sma50"]) else float(row["sma50"]),
                "sma150": None if pd.isna(row["sma150"]) else float(row["sma150"]),
                "sma200": None if pd.isna(row["sma200"]) else float(row["sma200"]),
                "ema21": None if pd.isna(row["ema21"]) else float(row["ema21"]),
            }
        )
    return {"ticker": ticker.upper(), "points": records}


def fetch_screener_india(
    syms: list[str],
    delay_sec: float = 0.35,
    session: Optional[requests.Session] = None,
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
) -> pd.DataFrame:
    """Politely fetch multi-quarter & annual P&L, margins, and FII/DII flows from Screener.in."""
    client = session or requests.Session()
    out = []
    total = len(syms)
    for idx, sym in enumerate(syms, start=1):
        if progress_cb:
            progress_cb(idx, total, sym)
        rec = {"name": sym}
        for _ in range(2):
            try:
                r = client.get(
                    f"https://www.screener.in/company/{sym}/consolidated/",
                    headers=DEFAULT_HEADERS,
                    timeout=15,
                )
                if r.status_code == 429:
                    time.sleep(2.5)
                    continue
                ratios, tables = parse_screener_html(r.text)
                if "quarters" not in tables or len(tables["quarters"][0]) < 5:
                    time.sleep(0.3)
                    r = client.get(
                        f"https://www.screener.in/company/{sym}/",
                        headers=DEFAULT_HEADERS,
                        timeout=15,
                    )
                    if r.status_code == 429:
                        time.sleep(2.5)
                        continue
                    ratios, tables = parse_screener_html(r.text)
                rec = extract_screener_metrics(sym, ratios, tables)
                break
            except Exception:
                break
        out.append(rec)
        if delay_sec > 0 and idx < total:
            time.sleep(delay_sec)
    return pd.DataFrame(out)
