"""Typer + Rich CLI for Momentum Trading Data Cruncher."""

from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
import typer
import uvicorn

from .config import DEFAULT_DB_PATH, DEFAULT_THEMATIC_MAP
from .data_sources import fetch_benchmark_returns, fetch_screener_india, fetch_yahoo_ohlcv_df
from .excel_export import build_excel_workbook
from .models import ScanConfig
from .screener import run_nse_screener
from .storage import RunStore
from .strategy import (
    classify_sepa_grade,
    classify_setup_status,
    compute_entry_stop,
    compute_position_plan,
    compute_technicals_from_ohlcv,
)

app = typer.Typer(
    name="cruncher",
    help="Momentum Trading Data Cruncher — Mark Minervini SEPA & 8-Point Trend Template tool for NSE India.",
    add_completion=False,
)
console = Console()


@app.command()
def scan(
    min_mcap_cr: float = typer.Option(2500.0, help="Minimum market cap in INR Crores."),
    capital: float = typer.Option(1_000_000.0, help="Portfolio capital in INR."),
    risk_pct: float = typer.Option(0.01, help="Max risk per trade (decimal, e.g. 0.01 = 1%)."),
    max_pos_pct: float = typer.Option(0.20, help="Max single-position cap (decimal, e.g. 0.20 = 20%)."),
    min_tt_score: int = typer.Option(7, help="Minimum 8-Point Trend Template score (6-8)."),
    no_screener: bool = typer.Option(False, help="Skip Screener.in scraping and use TradingView fundamentals only."),
    output: Optional[Path] = typer.Option(Path("output/Minervini_NSE_Screener.xlsx"), help="Optional Excel workbook path."),
    db_path: Path = typer.Option(DEFAULT_DB_PATH, help="SQLite database path."),
):
    """Run the full NSE Minervini SEPA scan, store results, and export a 6-tab Excel workbook."""
    cfg = ScanConfig(
        min_mcap_cr=min_mcap_cr,
        capital=capital,
        risk_pct=risk_pct,
        max_pos_pct=max_pos_pct,
        min_tt_score=min_tt_score,
        enrich_screener=not no_screener,
    )

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as prog:
        task = prog.add_task("Starting NSE scan...", total=None)

        def on_progress(stage: str, pct: int, msg: str):
            prog.update(task, description=f"[{pct:3d}%] {msg}")

        summary, records = run_nse_screener(cfg, progress_cb=on_progress)

    store = RunStore(db_path=db_path)
    store.save_run(summary, records)

    qual = [r for r in records if r.qualification_status == "QUALIFIED"]
    tbl = Table(title=f"NSE Minervini SEPA Qualified Leaders ({len(qual)} of {summary.universe_count})")
    tbl.add_column("Ticker", style="cyan bold")
    tbl.add_column("Theme / Tier")
    tbl.add_column("CMP", justify="right")
    tbl.add_column("RS 6M", justify="right")
    tbl.add_column("TT", justify="right")
    tbl.add_column("10D Rng", justify="right")
    tbl.add_column("Vol 5/50", justify="right")
    tbl.add_column("Q0 Sales/EPS", justify="right")
    tbl.add_column("Grade")
    tbl.add_column("Entry / Stop", justify="right")
    tbl.add_column("Shares", justify="right")

    for rec in qual[:25]:
        tbl.add_row(
            rec.ticker,
            f"{rec.focus_theme}\n[dim]{rec.cap_tier}[/dim]",
            f"₹{rec.price:,.2f}",
            f"{rec.rs6m:+.1f}%",
            f"{rec.tt_score}/8",
            f"{rec.r10_pct:.1f}%",
            f"{rec.vol_ratio:.2f}x" if rec.vol_ratio is not None else "—",
            f"{rec.q0_sales or 0:+.0f}% / {rec.q0_eps or 0:+.0f}%",
            rec.sepa_grade,
            f"₹{rec.entry_pivot:,.0f} / ₹{rec.stop_loss:,.0f}",
            str(rec.recommended_shares),
        )
    console.print(tbl)

    if output:
        out_file = build_excel_workbook(summary, records, output)
        console.print(f"[green]Excel workbook saved & formula-audited:[/green] {out_file.resolve()}")
    console.print(f"[green]Run ID saved to SQLite:[/green] {summary.run_id} ({db_path})")


@app.command()
def inspect(
    ticker: str = typer.Argument(..., help="NSE ticker symbol (e.g. BEL, SOLARINDS, RELIANCE)."),
    capital: float = typer.Option(1_000_000.0, help="Portfolio capital in INR."),
    risk_pct: float = typer.Option(0.01, help="Max risk per trade."),
    max_pos_pct: float = typer.Option(0.20, help="Max position weight cap."),
):
    """Inspect a single NSE stock against the 8-Point Trend Template, Screener.in, and Minervini Sizing."""
    sym = ticker.strip().upper()
    with console.status(f"Fetching Nifty 50 benchmark, {sym}.NS OHLCV, and Screener.in data..."):
        b3m, b6m, b1y = fetch_benchmark_returns()
        hist = fetch_yahoo_ohlcv_df(sym, range_str="2y")
        if hist is None:
            console.print(f"[red]Could not fetch Yahoo Finance data for {sym}.NS[/red]")
            raise typer.Exit(code=1)
        tech = compute_technicals_from_ohlcv(hist, b3m, b6m, b1y)
        if tech is None:
            console.print(f"[red]Insufficient 2Y history (<220 bars) for {sym}.NS[/red]")
            raise typer.Exit(code=1)
        sc_df = fetch_screener_india([sym], delay_sec=0)
        sc = sc_df.iloc[0].to_dict() if not sc_df.empty else {}

    entry, stop = compute_entry_stop(tech["price"], tech["sma50"], tech["swing10"], tech["pct_from_52h"])
    plan = compute_position_plan(capital, risk_pct, max_pos_pct, entry, stop)
    ann_s = sc.get("fy_sales_yoy") or sc.get("ttm_sales_yoy")
    ann_e = sc.get("fy_eps_yoy") or sc.get("ttm_eps_yoy")
    grade, fund_ok = classify_sepa_grade(
        sc.get("q0_sales_yoy"),
        sc.get("q0_eps_yoy"),
        ann_s,
        ann_e,
        sc.get("q0_opm_chg_bps"),
        sc.get("q0_npm_chg_bps"),
        sc.get("roce"),
    )
    setup = classify_setup_status(
        tech["price"], tech["sma50"], tech["pct_from_52h"], tech["r10_pct"], tech["vol_ratio"], tech["tt_score"]
    )

    console.print(f"\n[bold cyan]{sym}[/bold cyan] · ₹{tech['price']:,.2f} · [bold]{DEFAULT_THEMATIC_MAP.get(sym, 'Broader Market')}[/bold]")
    console.print(f"Setup: [bold]{setup}[/bold] | SEPA Grade: [bold]{grade}[/bold] | TT Score: [bold]{tech['tt_score']}/8[/bold]\n")

    tt_tbl = Table(title="8-Point Trend Template Audit")
    tt_tbl.add_column("Rule")
    tt_tbl.add_column("Status")
    checks = [
        ("TT1: Price > 150-DMA & 200-DMA", tech["tt1"]),
        ("TT2: 150-DMA > 200-DMA", tech["tt2"]),
        (f"TT3: 200-DMA Rising 1M ({tech['sma200_1m_pct']:+.2f}%)", tech["tt3"]),
        ("TT4: 50-DMA > 150-DMA & 200-DMA", tech["tt4"]),
        (f"TT5: Price > 50-DMA (₹{tech['sma50']:,.2f})", tech["tt5"]),
        (f"TT6: >=30% Above 52W Low ({tech['pct_above_52l']:+.1f}%)", tech["tt6"]),
        (f"TT7: Within 25% of 52W High ({tech['pct_from_52h']:+.1f}%)", tech["tt7"]),
        (f"TT8: RS > Nifty 50 (6M {tech['rs6m']:+.1f}%, 1Y {tech['rs1y']:+.1f}%)", tech["tt8"]),
    ]
    for label, ok in checks:
        tt_tbl.add_row(label, "[green]PASS[/green]" if ok else "[red]FAIL[/red]")
    console.print(tt_tbl)

    console.print(
        f"\n[bold]Fundamentals ({sc.get('latest_q', 'N/A')}):[/bold] "
        f"Q0 Sales {sc.get('q0_sales_yoy')}% | Q0 EPS {sc.get('q0_eps_yoy')}% | "
        f"OPM Chg {sc.get('q0_opm_chg_bps')} bps | ROCE {sc.get('roce')}% | Fund Pass: {fund_ok}"
    )
    console.print(
        f"[bold]Trade Plan (₹{capital:,.0f} cap):[/bold] "
        f"Entry ₹{plan.entry_pivot:,.2f} | Stop ₹{plan.stop_loss:,.2f} (-{plan.stop_pct*100:.2f}%) | "
        f"Shares {plan.recommended_shares} (₹{plan.position_value:,.0f}, {plan.weight_pct*100:.1f}%) | "
        f"1R ₹{plan.breakeven_1r:,.2f} | 2R ₹{plan.target_2r:,.2f} | 3R ₹{plan.target_3r:,.2f}\n"
    )


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", help="Bind host."),
    port: int = typer.Option(8000, help="Bind port."),
    reload: bool = typer.Option(False, help="Enable auto-reload for development."),
):
    """Launch the Momentum Trading Data Cruncher FastAPI server and web dashboard."""
    uvicorn.run("momentum_cruncher.api:app", host=host, port=port, reload=reload)


if __name__ == "__main__":
    app()
