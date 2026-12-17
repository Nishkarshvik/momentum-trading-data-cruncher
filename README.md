# Momentum Trading Data Cruncher

An open-source full-stack quantitative stock screener, fundamental acceleration analyzer, interactive dashboard, and risk-managed trade planner for **NSE India**, built around **Mark Minervini's SEPA (Specific Entry Point Analysis)** and **8-Point Trend Template** strategy.

## Key Capabilities

1. **Multi-Stage NSE Quantitative Pipeline**
   - **TradingView India Scanner**: Scans primary NSE equities down to a configurable market-cap floor (default `₹2,500 Cr`) and classifies stocks into SEBI/institutional Cap Tiers.
   - **Yahoo Finance 2Y Daily OHLCV Verifier**: Computes exact `50/150/200-DMA`, `200-DMA` 1-month slope, `TT1`–`TT8` PASS/FAIL flags, `14D ATR%`, `10D`/`20D` VCP range tightness, `5D/50D` volume dry-up ratio, and `3M/6M/1Y` Relative Strength vs. **Nifty 50 (`^NSEI`)**.
   - **Screener.in Fundamental Enrichment**: Politely scrapes consolidated (with standalone fallback) financials for `Q-2 → Q-1 → Q0` Sales & EPS YoY acceleration, annual/TTM growth, OPM/NPM expansion (bps), ROCE, ROE, Stock P/E, and FII/DII QoQ flows.
   - **SEPA Grading & Flexibility Tiers**: Classifies leaders into `Strict Core`, `Flexible Core`, `Hyper-Quarter`, and `Near-Miss Watchlist`.

2. **Risk-Managed Position Sizing & Trade Plan**
   - Technical stop-loss computed as the tighter of `10D Swing Low * 0.99` or `50-DMA * 0.985`, floored at `Entry * 0.922` (`<= 7.8%` max risk).
   - Share sizing bounded by both per-trade portfolio risk (`1.0%` default) and single-position weight cap (`20%` default):
     `Recommended Shares = MIN(INT(MaxRisk / StopDist), INT((Capital * CapPct) / Entry))`
   - Automatic `1R` breakeven, `2R` partial-profit target, and `3R` trailing target.

3. **FastAPI Backend + Interactive Web Dashboard**
   - Launch live asynchronous NSE scans with progress tracking, filter/sort qualified and near-miss stocks, inspect interactive 1Y price + DMA + volume charts with hover readouts, simulate position sizes live, and persist historical scan runs in SQLite.

4. **Formula-Driven 6-Tab Excel & CSV Export**
   - Exports a formatted, AutoFiltered, formula-audited `.xlsx` workbook (`Dashboard & Summary`, `Focus Themes`, `All Qualified`, `Risk & Trade Plan`, `Technical & VCP Audit`, `News, Watchlist & Catalysts`).

## Installation

```bash
git clone https://github.com/Nishkarshvik/momentum-trading-data-cruncher.git
cd momentum-trading-data-cruncher
pip install -e .
```

## Quick Start

### 1. Launch the Web Dashboard & API
```bash
cruncher serve --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000` in your browser.

### 2. Run a Full NSE Scan from CLI
```bash
cruncher scan --min-mcap-cr 2500 --capital 1000000 --output output/Minervini_NSE_Screener.xlsx
```

### 3. Inspect a Single NSE Ticker
```bash
cruncher inspect BEL
```

## Project Structure

```text
momentum_cruncher/
├── api.py            # FastAPI backend, async scan jobs, chart & export endpoints
├── cli.py            # Typer + Rich CLI (scan, inspect, serve)
├── config.py         # NSE cap-tier rules & thematic sector mappings
├── data_sources.py   # TradingView, Yahoo Finance OHLCV, and Screener.in parsers
├── excel_export.py   # 6-tab formula-driven Excel builder & formula auditor
├── models.py         # Pydantic schemas
├── screener.py       # End-to-end SEPA pipeline orchestrator
├── storage.py        # SQLite scan history store
├── strategy.py       # Trend Template (TT1-TT8), VCP, SEPA grading, sizing math
└── static/           # Interactive web dashboard (HTML/CSS/JS + SVG charts)
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## Disclaimer

This software is for educational, quantitative research, and data-crunching purposes only. It does not constitute financial or investment advice.
