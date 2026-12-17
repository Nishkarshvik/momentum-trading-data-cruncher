"""SQLite persistence layer for Momentum Trading Data Cruncher scan runs."""

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from typing import Iterator, Optional

from .models import ScanRunSummary, StockRecord


class RunStore:
    """Thread-safe SQLite store for completed Minervini scan runs and stock records."""

    def __init__(self, db_path: str | Path = "data/cruncher.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_runs (
                    run_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    summary_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_stocks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    qualification_status TEXT NOT NULL,
                    rs6m REAL NOT NULL,
                    record_json TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES scan_runs(run_id) ON DELETE CASCADE
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_scan_stocks_run ON scan_stocks(run_id)")

    def save_run(self, summary: ScanRunSummary, records: list[StockRecord]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO scan_runs (run_id, created_at, summary_json) VALUES (?, ?, ?)",
                (summary.run_id, summary.created_at, summary.model_dump_json()),
            )
            conn.execute("DELETE FROM scan_stocks WHERE run_id = ?", (summary.run_id,))
            conn.executemany(
                """
                INSERT INTO scan_stocks (run_id, ticker, qualification_status, rs6m, record_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        summary.run_id,
                        rec.ticker,
                        rec.qualification_status,
                        rec.rs6m,
                        rec.model_dump_json(),
                    )
                    for rec in records
                ],
            )

    def list_runs(self, limit: int = 20) -> list[ScanRunSummary]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT summary_json FROM scan_runs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [ScanRunSummary(**json.loads(r["summary_json"])) for r in rows]

    def get_run(self, run_id: str) -> Optional[tuple[ScanRunSummary, list[StockRecord]]]:
        with self._connect() as conn:
            run_row = conn.execute(
                "SELECT summary_json FROM scan_runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            if not run_row:
                return None
            stock_rows = conn.execute(
                "SELECT record_json FROM scan_stocks WHERE run_id = ? ORDER BY id ASC",
                (run_id,),
            ).fetchall()
        summary = ScanRunSummary(**json.loads(run_row["summary_json"]))
        records = [StockRecord(**json.loads(r["record_json"])) for r in stock_rows]
        return summary, records

    def get_latest_run(self) -> Optional[tuple[ScanRunSummary, list[StockRecord]]]:
        runs = self.list_runs(limit=1)
        if not runs:
            return None
        return self.get_run(runs[0].run_id)
