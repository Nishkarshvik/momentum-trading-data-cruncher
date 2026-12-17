"""6-tab formula-driven Excel workbook builder and formula auditor for NSE Minervini SEPA."""

from pathlib import Path
import re
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .models import ScanRunSummary, StockRecord


def _pv(val):
    return None if val is None else float(val) / 100.0


def audit_workbook_formulas(xlsx_path: str | Path) -> None:
    """Verify every formula cell has valid sheet references and balanced parentheses."""
    wb = openpyxl.load_workbook(xlsx_path, data_only=False)
    sheet_names = set(wb.sheetnames)
    for name in wb.sheetnames:
        ws = wb[name]
        for r in range(1, ws.max_row + 1):
            for c in range(1, ws.max_column + 1):
                val = ws.cell(r, c).value
                if isinstance(val, str) and val.startswith("="):
                    for ref_sheet in re.findall(r"'([^']+)'!", val):
                        if ref_sheet not in sheet_names:
                            raise ValueError(f"Broken sheet ref '{ref_sheet}' in {name}!R{r}C{c}: {val}")
                    if val.count("(") != val.count(")"):
                        raise ValueError(f"Unbalanced parentheses in {name}!R{r}C{c}: {val}")


def _style_header_row(ws, row_idx: int, headers: list[str], fill, border):
    for col_idx, text in enumerate(headers, start=1):
        cell = ws.cell(row=row_idx, column=col_idx, value=text)
        cell.fill = fill
        cell.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[row_idx].height = 26


def _autosize_columns(ws, max_width: int = 34):
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        best = 10
        for cell in col:
            val = str(cell.value or "")
            if val.startswith("="):
                continue
            best = max(best, min(len(val) + 3, max_width))
        ws.column_dimensions[col_letter].width = best


def build_excel_workbook(
    summary: ScanRunSummary,
    records: list[StockRecord],
    out_path: str | Path,
) -> Path:
    """Build the 6-tab Minervini SEPA & Risk-Managed Excel workbook and audit all formulas."""
    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    qual = [r for r in records if r.qualification_status == "QUALIFIED"]
    focus = [r for r in qual if r.is_focus_theme]
    near = [r for r in records if r.qualification_status != "QUALIFIED"]

    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    cur_fmt = "₹#,##0"
    price_fmt = "₹#,##0.00"
    navy = PatternFill("solid", fgColor="1B365D")
    slate = PatternFill("solid", fgColor="2C5282")
    zebra = PatternFill("solid", fgColor="F7FAFC")
    white = PatternFill("solid", fgColor="FFFFFF")
    inp_fill = PatternFill("solid", fgColor="FFF2CC")
    green = PatternFill("solid", fgColor="E2EFDA")
    amber = PatternFill("solid", fgColor="FCE4D6")
    thin = Side(style="thin", color="CBD5E0")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    n_q = len(qual)
    n_f = len(focus)
    n_w = len(near)
    q_sheet = f"All Qualified ({n_q})"
    f_sheet = f"Focus Themes ({n_f})"
    r_sheet = f"Risk & Trade Plan ({n_q})"
    t_sheet = f"Technical & VCP Audit ({n_q + n_w})"
    w_sheet = "News, Watchlist & Catalysts"

    # 1. Dashboard & Summary
    ws1 = wb.create_sheet("Dashboard & Summary")
    ws1["A1"] = f"MOMENTUM TRADING DATA CRUNCHER — NSE MINERVINI SEPA ({n_q} QUALIFIED)"
    ws1["A1"].font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    ws1["A1"].fill = navy
    ws1.merge_cells("A1:F1")
    ws1.row_dimensions[1].height = 30

    ws1["A3"], ws1["B3"] = "Scan Timestamp (UTC)", summary.created_at
    ws1["A4"], ws1["B4"] = "NSE Universe Scanned", summary.universe_count
    ws1["A5"], ws1["B5"] = "Nifty 50 3M / 6M / 1Y Return", f"{summary.bench_ret_3m:.1f}% / {summary.bench_ret_6m:.1f}% / {summary.bench_ret_1y:.1f}%"

    last_q_row = max(5, 4 + n_q)
    ws1["A7"], ws1["B7"] = "Qualified Stocks", f"=COUNTA('{q_sheet}'!A5:A{last_q_row})" if n_q else 0
    ws1["A8"], ws1["B8"] = "Focus Theme Leaders", f"=COUNTA('{f_sheet}'!A5:A{max(5, 4 + n_f)})" if n_f else 0
    ws1["A9"], ws1["B9"] = "Avg 6M RS vs Nifty 50", f"=AVERAGE('{q_sheet}'!N5:N{last_q_row})" if n_q else 0
    ws1["B9"].number_format = "0.0%"
    ws1["A10"], ws1["B10"] = "VCP Tight Pivots (10D <=15%, Vol <0.85x)", f"=COUNTIF('{t_sheet}'!N5:N{max(5, 4 + n_q + n_w)},\"YES\")" if (n_q + n_w) else 0

    ws1["D7"], ws1["E7"] = "Grade Breakdown", "Count"
    ws1["D7"].fill = slate; ws1["D7"].font = Font(bold=True, color="FFFFFF")
    ws1["E7"].fill = slate; ws1["E7"].font = Font(bold=True, color="FFFFFF")
    for idx, grade in enumerate(("Strict Core", "Flexible Core", "Hyper-Quarter"), start=8):
        ws1[f"D{idx}"] = grade
        ws1[f"E{idx}"] = f"=COUNTIF('{q_sheet}'!U5:U{last_q_row},\"{grade}\")" if n_q else 0

    ws1["D12"], ws1["E12"] = "Cap Tier Breakdown", "Count"
    ws1["D12"].fill = slate; ws1["D12"].font = Font(bold=True, color="FFFFFF")
    ws1["E12"].fill = slate; ws1["E12"].font = Font(bold=True, color="FFFFFF")
    tiers = (
        "Large Cap (Top 100)",
        "Mid Cap (SEBI 101-250)",
        "Mid Cap (₹10k–₹37k Cr)",
        "Mid Cap (₹5k–₹10k Cr)",
        "Emerging Mid/Small (₹2.5k–₹5k Cr)",
    )
    for idx, tier in enumerate(tiers, start=13):
        ws1[f"D{idx}"] = tier
        ws1[f"E{idx}"] = f"=COUNTIF('{q_sheet}'!E5:E{last_q_row},\"{tier}\")" if n_q else 0

    # 2. Focus Themes
    ws_f = wb.create_sheet(f_sheet)
    ws_f["A1"] = f"PRIORITY FOCUS THEMES — AI INFRA, SEMICONDUCTORS/EMS & DEFENSE ({n_f})"
    ws_f["A1"].font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    ws_f["A1"].fill = navy
    ws_f.merge_cells("A1:N1")
    hdrs_f = [
        "Ticker", "Company", "Focus Theme", "Cap Tier", "Mcap (Cr)", "CMP",
        "% From 52H", "RS 6M", "TT Score", "Q0 Sales YoY", "Q0 EPS YoY",
        "OPM Chg (bps)", "SEPA Grade", "Setup Status",
    ]
    _style_header_row(ws_f, 4, hdrs_f, slate, border)
    ws_f.freeze_panes = "C5"
    if n_f:
        ws_f.auto_filter.ref = f"A4:{get_column_letter(len(hdrs_f))}{4 + n_f}"
    for idx, rec in enumerate(focus):
        r = idx + 5
        vals = [
            rec.ticker, rec.company, rec.focus_theme, rec.cap_tier, rec.mcap_cr,
            rec.price, rec.pct_from_52h / 100.0, rec.rs6m / 100.0, rec.tt_score,
            _pv(rec.q0_sales), _pv(rec.q0_eps), rec.opm_bps, rec.sepa_grade, rec.setup_status,
        ]
        for c, v in enumerate(vals, 1):
            cell = ws_f.cell(row=r, column=c, value=v)
            cell.border = border
            cell.fill = zebra if r % 2 == 0 else white
            if c == 5: cell.number_format = cur_fmt
            elif c == 6: cell.number_format = price_fmt
            elif c in (7, 8, 10, 11): cell.number_format = "0.0%"

    # 3. All Qualified Stocks
    ws_q = wb.create_sheet(q_sheet)
    ws_q["A1"] = f"ALL QUALIFIED NSE MOMENTUM LEADERS ({n_q})"
    ws_q["A1"].font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    ws_q["A1"].fill = navy
    ws_q.merge_cells("A1:V1")
    hdrs_q = [
        "Ticker", "Company", "Theme Tag", "Sector", "Cap Tier", "Mcap (Cr)", "CMP",
        "52W High", "52W Low", "% From 52H", "% Above 52L", "50-DMA", "200-DMA",
        "RS 6M", "TT Score", "Q0 Sales YoY", "Q0 EPS YoY", "Ann Sales YoY",
        "Ann EPS YoY", "OPM Chg (bps)", "SEPA Grade", "Setup Status",
    ]
    _style_header_row(ws_q, 4, hdrs_q, slate, border)
    ws_q.freeze_panes = "C5"
    if n_q:
        ws_q.auto_filter.ref = f"A4:{get_column_letter(len(hdrs_q))}{4 + n_q}"
    for idx, rec in enumerate(qual):
        r = idx + 5
        vals = [
            rec.ticker, rec.company, rec.focus_theme, rec.sector, rec.cap_tier,
            rec.mcap_cr, rec.price, rec.high52, rec.low52,
            f"=(G{r}/H{r})-1", f"=(G{r}/I{r})-1", rec.sma50, rec.sma200,
            rec.rs6m / 100.0, rec.tt_score, _pv(rec.q0_sales), _pv(rec.q0_eps),
            _pv(rec.ann_sales), _pv(rec.ann_eps), rec.opm_bps, rec.sepa_grade, rec.setup_status,
        ]
        for c, v in enumerate(vals, 1):
            cell = ws_q.cell(row=r, column=c, value=v)
            cell.border = border
            cell.fill = zebra if r % 2 == 0 else white
            if c == 6: cell.number_format = cur_fmt
            elif c in (7, 8, 9, 12, 13): cell.number_format = price_fmt
            elif c in (10, 11, 14, 16, 17, 18, 19): cell.number_format = "0.0%"

    # 4. Risk & Trade Plan
    ws_r = wb.create_sheet(r_sheet)
    ws_r["A1"] = "MINERVINI RISK MANAGEMENT & POSITION SIZING PLAN"
    ws_r["A1"].font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    ws_r["A1"].fill = navy
    ws_r.merge_cells("A1:O1")
    ws_r["A4"], ws_r["B4"] = "Portfolio Capital", summary.capital
    ws_r["A5"], ws_r["B5"] = "Max Risk / Trade", summary.risk_pct
    ws_r["A6"], ws_r["B6"] = "Max Risk Amount", "=B4*B5"
    ws_r["A7"], ws_r["B7"] = "Max Position Weight Cap", summary.max_pos_pct
    for rr in (4, 5, 7):
        ws_r.cell(rr, 2).fill = inp_fill
    ws_r.cell(6, 2).fill = green
    ws_r["B4"].number_format = cur_fmt
    ws_r["B6"].number_format = cur_fmt
    ws_r["B5"].number_format = "0.0%"
    ws_r["B7"].number_format = "0.0%"

    hdrs_r = [
        "Ticker", "CMP", "50-DMA", "Entry Pivot", "Stop-Loss", "Stop Dist", "Stop %",
        "Risk Shares", "Cap Shares", "Rec Shares", "Pos Value", "Weight %",
        "Actual Risk", "T1 (2R)", "T2 (3R)",
    ]
    _style_header_row(ws_r, 9, hdrs_r, slate, border)
    ws_r.freeze_panes = "B10"
    if n_q:
        ws_r.auto_filter.ref = f"A9:{get_column_letter(len(hdrs_r))}{9 + n_q}"
    for idx, rec in enumerate(qual):
        r = idx + 10
        qr = idx + 5
        vals = [
            f"='{q_sheet}'!A{qr}", f"='{q_sheet}'!G{qr}", f"='{q_sheet}'!L{qr}",
            rec.entry_pivot, rec.stop_loss, f"=D{r}-E{r}", f"=F{r}/D{r}",
            f"=INT($B$6/F{r})", f"=INT(($B$4*$B$7)/D{r})", f"=MIN(H{r},I{r})",
            f"=J{r}*D{r}", f"=K{r}/$B$4", f"=J{r}*F{r}", f"=D{r}+(2*F{r})", f"=D{r}+(3*F{r})",
        ]
        for c, v in enumerate(vals, 1):
            cell = ws_r.cell(row=r, column=c, value=v)
            cell.border = border
            cell.fill = zebra if r % 2 == 0 else white
            if c in (2, 3, 4, 5, 6, 14, 15): cell.number_format = price_fmt
            elif c in (7, 12): cell.number_format = "0.0%"
            elif c in (11, 13): cell.number_format = cur_fmt

    # 5. Technical & VCP Audit
    all_audit = qual + near
    ws_t = wb.create_sheet(t_sheet)
    ws_t["A1"] = f"8-POINT TREND TEMPLATE & VCP BASE TIGHTNESS AUDIT ({len(all_audit)})"
    ws_t["A1"].font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    ws_t["A1"].fill = navy
    ws_t.merge_cells("A1:P1")
    hdrs_t = [
        "Ticker", "Status", "TT Score", "TT1", "TT2", "TT3", "TT4", "TT5",
        "TT6", "TT7", "TT8", "10D Range %", "5D/50D Vol Ratio", "VCP Tight",
        "ATR %", "200-DMA 1M Slope %",
    ]
    _style_header_row(ws_t, 4, hdrs_t, slate, border)
    ws_t.freeze_panes = "C5"
    if all_audit:
        ws_t.auto_filter.ref = f"A4:{get_column_letter(len(hdrs_t))}{4 + len(all_audit)}"
    for idx, rec in enumerate(all_audit):
        r = idx + 5
        pf = lambda b: "PASS" if b else "FAIL"
        vals = [
            rec.ticker, rec.qualification_status, rec.tt_score,
            pf(rec.tt1), pf(rec.tt2), pf(rec.tt3), pf(rec.tt4),
            pf(rec.tt5), pf(rec.tt6), pf(rec.tt7), pf(rec.tt8),
            rec.r10_pct / 100.0, rec.vol_ratio, "YES" if rec.is_vcp_tight else "NO",
            rec.atr_pct / 100.0, rec.sma200_1m_pct / 100.0,
        ]
        for c, v in enumerate(vals, 1):
            cell = ws_t.cell(row=r, column=c, value=v)
            cell.border = border
            cell.fill = green if v == "PASS" or v == "YES" else (amber if v == "FAIL" else (zebra if r % 2 == 0 else white))
            if c in (12, 15, 16): cell.number_format = "0.0%"

    # 6. News, Watchlist & Catalysts
    ws_w = wb.create_sheet(w_sheet)
    ws_w["A1"] = f"HIGH-CONVICTION NEAR-MISS WATCHLIST & CATALYST TRACKER ({n_w})"
    ws_w["A1"].font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    ws_w["A1"].fill = navy
    ws_w.merge_cells("A1:J1")
    hdrs_w = [
        "Ticker", "Company", "Theme Tag", "CMP", "TT Score", "RS 6M",
        "Q0 Sales YoY", "Q0 EPS YoY", "Watchlist Trigger / Miss Reason", "Catalyst Notes",
    ]
    _style_header_row(ws_w, 4, hdrs_w, slate, border)
    ws_w.freeze_panes = "C5"
    if n_w:
        ws_w.auto_filter.ref = f"A4:{get_column_letter(len(hdrs_w))}{4 + n_w}"
    for idx, rec in enumerate(near):
        r = idx + 5
        vals = [
            rec.ticker, rec.company, rec.focus_theme, rec.price, rec.tt_score,
            rec.rs6m / 100.0, _pv(rec.q0_sales), _pv(rec.q0_eps),
            rec.near_miss_reason or rec.setup_status,
            f"Pivot watch near ₹{rec.entry_pivot:,.2f} (10D high ₹{rec.high10:,.2f})",
        ]
        for c, v in enumerate(vals, 1):
            cell = ws_w.cell(row=r, column=c, value=v)
            cell.border = border
            cell.fill = zebra if r % 2 == 0 else white
            if c == 4: cell.number_format = price_fmt
            elif c in (6, 7, 8): cell.number_format = "0.0%"

    for sheet in (ws1, ws_f, ws_q, ws_r, ws_t, ws_w):
        _autosize_columns(sheet)

    wb.save(out_file)
    audit_workbook_formulas(out_file)
    return out_file
