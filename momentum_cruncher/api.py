"""FastAPI backend and static dashboard server for Momentum Trading Data Cruncher."""

from concurrent.futures import ThreadPoolExecutor
import csv
import io
from pathlib import Path
import threading
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .config import DEFAULT_DB_PATH, DEFAULT_EXPORT_DIR
from .data_sources import fetch_yahoo_chart_series
from .excel_export import build_excel_workbook
from .models import ScanConfig, ScanJobStatus, TradePlanInput, TradePlanOutput
from .screener import run_nse_screener
from .storage import RunStore
from .strategy import compute_position_plan

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(
    db_path: str | Path = DEFAULT_DB_PATH,
    export_dir: str | Path = DEFAULT_EXPORT_DIR,
) -> FastAPI:
    """Create and configure the Momentum Trading Data Cruncher FastAPI application."""
    app = FastAPI(
        title="Momentum Trading Data Cruncher",
        description="Mark Minervini SEPA & 8-Point Trend Template Screener, Screener.in Analyzer, and Risk Planner for NSE India.",
        version="0.1.0",
    )
    store = RunStore(db_path=db_path)
    out_dir = Path(export_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    jobs: dict[str, ScanJobStatus] = {}
    jobs_lock = threading.Lock()
    executor = ThreadPoolExecutor(max_workers=2)

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/", response_class=HTMLResponse)
    def index():
        idx_file = STATIC_DIR / "index.html"
        if not idx_file.exists():
            return HTMLResponse("<h1>Momentum Trading Data Cruncher API</h1>", status_code=200)
        return HTMLResponse(idx_file.read_text(encoding="utf-8"))

    @app.get("/api/health")
    def health():
        return {"status": "ok", "service": "momentum-trading-data-cruncher"}

    @app.get("/api/runs")
    def list_runs():
        return {"runs": [r.model_dump() for r in store.list_runs(limit=30)]}

    @app.get("/api/runs/latest")
    def get_latest_run():
        res = store.get_latest_run()
        if not res:
            return {"summary": None, "stocks": []}
        summary, records = res
        return {
            "summary": summary.model_dump(),
            "stocks": [r.model_dump() for r in records],
        }

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str):
        res = store.get_run(run_id)
        if not res:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
        summary, records = res
        return {
            "summary": summary.model_dump(),
            "stocks": [r.model_dump() for r in records],
        }

    def _run_job(job_id: str, config: ScanConfig):
        def on_progress(stage: str, pct: int, msg: str):
            with jobs_lock:
                jobs[job_id] = ScanJobStatus(
                    job_id=job_id,
                    status="running",
                    stage=stage,
                    progress_pct=pct,
                    message=msg,
                )

        try:
            summary, records = run_nse_screener(config, progress_cb=on_progress)
            store.save_run(summary, records)
            with jobs_lock:
                jobs[job_id] = ScanJobStatus(
                    job_id=job_id,
                    status="completed",
                    stage="done",
                    progress_pct=100,
                    message=f"Completed: {summary.qualified_count} qualified, {summary.near_miss_count} near-misses.",
                    run_id=summary.run_id,
                )
        except Exception as exc:
            with jobs_lock:
                jobs[job_id] = ScanJobStatus(
                    job_id=job_id,
                    status="failed",
                    stage="error",
                    progress_pct=100,
                    message="Scan failed",
                    error=str(exc),
                )

    @app.post("/api/scans", response_model=ScanJobStatus)
    def start_scan(config: ScanConfig):
        job_id = uuid.uuid4().hex[:10]
        status = ScanJobStatus(
            job_id=job_id,
            status="pending",
            stage="queued",
            progress_pct=0,
            message="Queued NSE Minervini SEPA scan...",
        )
        with jobs_lock:
            jobs[job_id] = status
        executor.submit(_run_job, job_id, config)
        return status

    @app.get("/api/scans/{job_id}", response_model=ScanJobStatus)
    def get_scan_status(job_id: str):
        with jobs_lock:
            job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
        return job

    @app.get("/api/stocks/{ticker}/chart")
    def get_stock_chart(ticker: str, days: int = 240):
        try:
            return fetch_yahoo_chart_series(ticker.upper(), days=max(60, min(days, 500)))
        except Exception as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.post("/api/trade-plan/simulate", response_model=TradePlanOutput)
    def simulate_trade_plan(payload: TradePlanInput):
        if payload.stop_loss >= payload.entry_pivot:
            raise HTTPException(status_code=400, detail="stop_loss must be strictly below entry_pivot")
        return compute_position_plan(
            capital=payload.capital,
            risk_pct=payload.risk_pct,
            max_pos_pct=payload.max_pos_pct,
            entry_pivot=payload.entry_pivot,
            stop_loss=payload.stop_loss,
        )

    @app.get("/api/runs/{run_id}/export/excel")
    def export_excel(run_id: str):
        res = store.get_run(run_id)
        if not res:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
        summary, records = res
        xlsx_path = out_dir / f"Minervini_NSE_{run_id}.xlsx"
        build_excel_workbook(summary, records, xlsx_path)
        return FileResponse(
            path=str(xlsx_path),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=f"Momentum_Trading_Data_Cruncher_{run_id}.xlsx",
        )

    @app.get("/api/runs/{run_id}/export/csv")
    def export_csv(run_id: str):
        res = store.get_run(run_id)
        if not res:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
        _, records = res
        buf = io.StringIO()
        if records:
            fields = list(records[0].model_dump().keys())
            writer = csv.DictWriter(buf, fieldnames=fields)
            writer.writeheader()
            for rec in records:
                writer.writerow(rec.model_dump())
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=Momentum_Trading_Data_Cruncher_{run_id}.csv"},
        )

    return app


app = create_app()
