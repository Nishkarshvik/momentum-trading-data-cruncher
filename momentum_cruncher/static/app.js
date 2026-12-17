const state = {
  runs: [],
  currentRunId: null,
  summary: null,
  stocks: [],
  activeTab: "qualified",
  sortBy: "rs6m",
  sortDir: "desc",
  selectedStock: null,
  pollTimer: null,
};

const els = {
  runSelect: document.getElementById("runSelect"),
  exportExcelBtn: document.getElementById("exportExcelBtn"),
  exportCsvBtn: document.getElementById("exportCsvBtn"),
  toggleConfigBtn: document.getElementById("toggleConfigBtn"),
  scanConfigPanel: document.getElementById("scanConfigPanel"),
  launchScanBtn: document.getElementById("launchScanBtn"),
  scanProgressBar: document.getElementById("scanProgressBar"),
  progressStage: document.getElementById("progressStage"),
  progressMsg: document.getElementById("progressMsg"),
  progressPct: document.getElementById("progressPct"),
  progressFill: document.getElementById("progressFill"),
  kpiQualified: document.getElementById("kpiQualified"),
  kpiFocusSub: document.getElementById("kpiFocusSub"),
  kpiAvgRs: document.getElementById("kpiAvgRs"),
  kpiBenchSub: document.getElementById("kpiBenchSub"),
  kpiVcp: document.getElementById("kpiVcp"),
  kpiNearMiss: document.getElementById("kpiNearMiss"),
  kpiUniverseSub: document.getElementById("kpiUniverseSub"),
  tableSection: document.getElementById("tableSection"),
  simulatorSection: document.getElementById("simulatorSection"),
  searchInput: document.getElementById("searchInput"),
  capTierFilter: document.getElementById("capTierFilter"),
  gradeFilter: document.getElementById("gradeFilter"),
  vcpOnlyFilter: document.getElementById("vcpOnlyFilter"),
  rowCountBadge: document.getElementById("rowCountBadge"),
  stocksBody: document.getElementById("stocksBody"),
  detailModal: document.getElementById("detailModal"),
  closeModalBtn: document.getElementById("closeModalBtn"),
};

const fmtNum = (v, d = 1) => (v === null || v === undefined || Number.isNaN(v) ? "—" : Number(v).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }));
const fmtInr = (v, d = 0) => (v === null || v === undefined ? "—" : `₹${fmtNum(v, d)}`);
const fmtPct = (v, d = 1) => (v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${Number(v).toFixed(d)}%`);

function gradeBadge(grade) {
  if (grade === "Strict Core") return `<span class="badge badge-pass">Strict Core</span>`;
  if (grade === "Hyper-Quarter") return `<span class="badge badge-violet">Hyper-Quarter</span>`;
  if (grade === "Near-Miss") return `<span class="badge badge-warn">Near-Miss</span>`;
  return `<span class="badge badge-info">${grade}</span>`;
}

async function fetchJSON(url, opts) {
  const res = await fetch(url, opts);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

async function loadRuns(selectRunId = null) {
  const data = await fetchJSON("/api/runs");
  state.runs = data.runs || [];
  els.runSelect.innerHTML = "";
  if (!state.runs.length) {
    els.runSelect.innerHTML = `<option value="">No saved runs</option>`;
    els.exportExcelBtn.disabled = true;
    els.exportCsvBtn.disabled = true;
    return;
  }
  for (const r of state.runs) {
    const opt = document.createElement("option");
    opt.value = r.run_id;
    opt.textContent = `${r.created_at.slice(0, 16).replace("T", " ")} UTC (${r.qualified_count} qual)`;
    els.runSelect.appendChild(opt);
  }
  const target = selectRunId || state.runs[0].run_id;
  els.runSelect.value = target;
  await loadRunData(target);
}

async function loadRunData(runId) {
  const data = await fetchJSON(`/api/runs/${runId}`);
  state.currentRunId = runId;
  state.summary = data.summary;
  state.stocks = data.stocks || [];
  els.exportExcelBtn.disabled = false;
  els.exportCsvBtn.disabled = false;
  populateCapTiers();
  renderKPIs();
  renderTable();
}

function populateCapTiers() {
  const tiers = [...new Set(state.stocks.map((s) => s.cap_tier).filter(Boolean))];
  const cur = els.capTierFilter.value;
  els.capTierFilter.innerHTML = `<option value="ALL">All Cap Tiers</option>`;
  for (const t of tiers) {
    const opt = document.createElement("option");
    opt.value = t;
    opt.textContent = t;
    els.capTierFilter.appendChild(opt);
  }
  if (tiers.includes(cur)) els.capTierFilter.value = cur;
}

function renderKPIs() {
  const s = state.summary;
  if (!s) return;
  const focusCount = state.stocks.filter((r) => r.qualification_status === "QUALIFIED" && r.is_focus_theme).length;
  els.kpiQualified.textContent = s.qualified_count;
  els.kpiFocusSub.textContent = `${focusCount} in AI / Semicon / Defense themes`;
  els.kpiAvgRs.textContent = fmtPct(s.avg_rs6m, 1);
  els.kpiBenchSub.textContent = `Nifty 50 3M ${fmtPct(s.bench_ret_3m)} · 6M ${fmtPct(s.bench_ret_6m)} · 1Y ${fmtPct(s.bench_ret_1y)}`;
  els.kpiVcp.textContent = s.vcp_tight_count;
  els.kpiNearMiss.textContent = s.near_miss_count;
  els.kpiUniverseSub.textContent = `Scanned ${s.universe_count} NSE stocks (≥₹${fmtNum(s.min_mcap_cr, 0)} Cr)`;
}

function getFilteredStocks() {
  const q = els.searchInput.value.trim().toLowerCase();
  const cap = els.capTierFilter.value;
  const grade = els.gradeFilter.value;
  const vcpOnly = els.vcpOnlyFilter.checked;

  let list = state.stocks.filter((s) => {
    if (state.activeTab === "qualified" && s.qualification_status !== "QUALIFIED") return false;
    if (state.activeTab === "focus" && (s.qualification_status !== "QUALIFIED" || !s.is_focus_theme)) return false;
    if (state.activeTab === "nearmiss" && s.qualification_status === "QUALIFIED") return false;
    if (cap !== "ALL" && s.cap_tier !== cap) return false;
    if (grade !== "ALL" && s.sepa_grade !== grade) return false;
    if (vcpOnly && !s.is_vcp_tight) return false;
    if (q) {
      const hay = `${s.ticker} ${s.company} ${s.focus_theme} ${s.sector}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const key = state.sortBy;
  const dir = state.sortDir === "asc" ? 1 : -1;
  list.sort((a, b) => {
    const va = a[key] ?? -Infinity;
    const vb = b[key] ?? -Infinity;
    if (typeof va === "string" || typeof vb === "string") {
      return String(va).localeCompare(String(vb)) * dir;
    }
    return (Number(va) - Number(vb)) * dir;
  });
  return list;
}

function renderTable() {
  const rows = getFilteredStocks();
  els.rowCountBadge.textContent = `${rows.length} stocks`;
  if (!rows.length) {
    els.stocksBody.innerHTML = `<tr><td colspan="15" class="empty-cell">No stocks match the current filters.</td></tr>`;
    return;
  }

  els.stocksBody.innerHTML = rows.map((s) => {
    const rsCls = s.rs6m >= 0 ? "pos" : "neg";
    const opmCls = s.opm_bps > 0 ? "pos" : (s.opm_bps < 0 ? "neg" : "");
    const vcpBadge = s.is_vcp_tight ? `<span class="badge badge-pass">VCP</span>` : "";
    return `
      <tr data-ticker="${s.ticker}">
        <td>
          <span class="ticker-cell">${s.ticker}</span> ${vcpBadge}
          <span class="sub-text">${s.company}</span>
        </td>
        <td>
          <span>${s.cap_tier}</span>
          <span class="sub-text">${s.focus_theme}</span>
        </td>
        <td class="num">${fmtNum(s.mcap_cr, 0)}</td>
        <td class="num">${fmtInr(s.price, 2)}</td>
        <td class="num ${s.pct_from_52h >= -5 ? "pos" : ""}">${fmtPct(s.pct_from_52h, 1)}</td>
        <td class="num ${rsCls}">${fmtPct(s.rs6m, 1)}</td>
        <td class="num"><strong>${s.tt_score}/8</strong></td>
        <td class="num ${s.r10_pct <= 15 ? "pos" : ""}">${fmtNum(s.r10_pct, 1)}%</td>
        <td class="num ${s.vol_ratio !== null && s.vol_ratio < 0.85 ? "pos" : ""}">${s.vol_ratio !== null ? `${s.vol_ratio.toFixed(2)}x` : "—"}</td>
        <td class="num ${s.q0_sales >= 25 ? "pos" : ""}">${fmtPct(s.q0_sales, 1)}</td>
        <td class="num ${s.q0_eps >= 25 ? "pos" : ""}">${fmtPct(s.q0_eps, 1)}</td>
        <td class="num ${opmCls}">${s.opm_bps !== null ? `${s.opm_bps > 0 ? "+" : ""}${Math.round(s.opm_bps)}` : "—"}</td>
        <td>
          ${gradeBadge(s.sepa_grade)}
          <span class="sub-text">${s.near_miss_reason || s.setup_status}</span>
        </td>
        <td class="num">${s.recommended_shares}</td>
        <td class="num warn">${fmtNum(s.stop_pct, 1)}%</td>
      </tr>
    `;
  }).join("");

  els.stocksBody.querySelectorAll("tr[data-ticker]").forEach((tr) => {
    tr.addEventListener("click", () => {
      const stock = state.stocks.find((x) => x.ticker === tr.dataset.ticker);
      if (stock) openStockModal(stock);
    });
  });
}

async function openStockModal(stock) {
  state.selectedStock = stock;
  document.getElementById("modalTicker").textContent = `${stock.ticker} · ${fmtInr(stock.price, 2)}`;
  document.getElementById("modalCompany").textContent = `${stock.company} · ${stock.cap_tier} · ${stock.focus_theme}`;
  document.getElementById("modalGradeBadge").outerHTML = `<span id="modalGradeBadge">${gradeBadge(stock.sepa_grade)}</span>`;
  document.getElementById("modalSetupBadge").textContent = stock.setup_status;

  const ttDescriptions = [
    ["TT1", "Price > 150-DMA & 200-DMA", stock.tt1],
    ["TT2", "150-DMA > 200-DMA", stock.tt2],
    ["TT3", `200-DMA Rising 1M (${fmtPct(stock.sma200_1m_pct, 2)})`, stock.tt3],
    ["TT4", "50-DMA > 150-DMA & 200-DMA", stock.tt4],
    ["TT5", `Price > 50-DMA (${fmtInr(stock.sma50, 2)})`, stock.tt5],
    ["TT6", `>=30% Above 52W Low (${fmtPct(stock.pct_above_52l, 1)})`, stock.tt6],
    ["TT7", `Within 25% of 52W High (${fmtPct(stock.pct_from_52h, 1)})`, stock.tt7],
    ["TT8", `RS Outperforms Nifty 50 (6M ${fmtPct(stock.rs6m, 1)})`, stock.tt8],
  ];
  document.getElementById("ttChecklist").innerHTML = ttDescriptions.map(([code, label, ok]) => `
    <div class="tt-item">
      <span><strong>${code}</strong> · ${label}</span>
      <span class="badge ${ok ? "badge-pass" : "badge-fail"}">${ok ? "PASS" : "FAIL"}</span>
    </div>
  `).join("");

  const fundPairs = [
    ["Latest Quarter", stock.latest_q || "TradingView FQ"],
    ["Sales YoY (Q-2 → Q-1 → Q0)", `${fmtPct(stock.q2_sales)} → ${fmtPct(stock.q1_sales)} → ${fmtPct(stock.q0_sales)}`],
    ["EPS YoY (Q-2 → Q-1 → Q0)", `${fmtPct(stock.q2_eps)} → ${fmtPct(stock.q1_eps)} → ${fmtPct(stock.q0_eps)}`],
    ["Annual Sales / EPS YoY", `${fmtPct(stock.ann_sales)} / ${fmtPct(stock.ann_eps)}`],
    ["OPM / NPM Chg (bps)", `${stock.opm_bps ?? "—"} / ${stock.npm_bps ?? "—"} bps`],
    ["ROCE / ROE / P/E", `${stock.roce ?? "—"}% / ${stock.roe ?? "—"}% / ${stock.pe ?? "—"}x`],
    ["FII / DII QoQ Chg", `${stock.fii_chg ?? "—"}% / ${stock.dii_chg ?? "—"}%`],
    ["10D Range / Vol Ratio / ATR%", `${stock.r10_pct}% / ${stock.vol_ratio ?? "—"}x / ${stock.atr_pct}%`],
  ];
  document.getElementById("fundamentalsGrid").innerHTML = fundPairs.map(([k, v]) => `
    <span class="kv-label">${k}</span><span class="kv-val">${v}</span>
  `).join("");

  const planPairs = [
    ["Entry Pivot", fmtInr(stock.entry_pivot, 2)],
    ["Technical Stop-Loss", `${fmtInr(stock.stop_loss, 2)} (-${stock.stop_pct}%)`],
    ["Recommended Shares", `${stock.recommended_shares} shares`],
    ["Position Value (Weight)", `${fmtInr(stock.position_value, 0)} (${stock.weight_pct}%)`],
    ["Actual Rupee Risk", fmtInr(stock.actual_risk_amt, 0)],
    ["1R Breakeven Trigger", fmtInr(stock.breakeven_1r, 2)],
    ["Target 1 (2R, 50% Exit)", fmtInr(stock.target_2r, 2)],
    ["Target 2 (3R, Trail 21-EMA)", fmtInr(stock.target_3r, 2)],
  ];
  document.getElementById("tradePlanGrid").innerHTML = planPairs.map(([k, v]) => `
    <span class="kv-label">${k}</span><span class="kv-val">${v}</span>
  `).join("");

  els.detailModal.classList.remove("hidden");
  const chartBox = document.getElementById("chartContainer");
  chartBox.textContent = "Loading Yahoo Finance 1Y chart...";
  try {
    const chartData = await fetchJSON(`/api/stocks/${encodeURIComponent(stock.ticker)}/chart?days=220`);
    renderSvgChart(chartBox, chartData.points, stock);
  } catch (err) {
    chartBox.textContent = `Chart unavailable: ${err.message}`;
  }
}

function renderSvgChart(container, points, stock) {
  if (!points || !points.length) {
    container.textContent = "No chart data points available.";
    return;
  }
  const w = 960, h = 290, padL = 56, padR = 16, padT = 16, padB = 28;
  const priceH = 200;
  const vals = points.flatMap((p) => [p.high, p.low, p.sma50, p.sma150, p.sma200].filter((x) => x !== null));
  vals.push(stock.entry_pivot, stock.stop_loss);
  const minP = Math.min(...vals) * 0.98;
  const maxP = Math.max(...vals) * 1.02;
  const maxVol = Math.max(...points.map((p) => p.volume || 1));

  const xAt = (i) => padL + (i / Math.max(points.length - 1, 1)) * (w - padL - padR);
  const yAt = (p) => padT + ((maxP - p) / Math.max(maxP - minP, 1)) * priceH;

  const linePath = (key) => {
    let d = "";
    points.forEach((pt, i) => {
      if (pt[key] === null || pt[key] === undefined) return;
      d += `${d ? "L" : "M"}${xAt(i).toFixed(1)},${yAt(pt[key]).toFixed(1)} `;
    });
    return d;
  };

  const volBars = points.map((pt, i) => {
    const barH = ((pt.volume || 0) / maxVol) * 44;
    const x = xAt(i);
    const y = h - padB - barH;
    const up = pt.close >= pt.open;
    return `<rect x="${(x - 1.4).toFixed(1)}" y="${y.toFixed(1)}" width="2.8" height="${barH.toFixed(1)}" fill="${up ? "rgba(34,197,94,0.45)" : "rgba(239,68,68,0.45)"}"/>`;
  }).join("");

  const gridLines = [0, 0.25, 0.5, 0.75, 1].map((t) => {
    const p = minP + (maxP - minP) * (1 - t);
    const y = padT + priceH * t;
    return `<line x1="${padL}" y1="${y}" x2="${w - padR}" y2="${y}" stroke="#1e293b" stroke-dasharray="3,3"/><text x="${padL - 6}" y="${y + 4}" fill="#8ea2c0" font-size="10" text-anchor="end">₹${Math.round(p)}</text>`;
  }).join("");

  const entryY = yAt(stock.entry_pivot);
  const stopY = yAt(stock.stop_loss);

  container.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block;" id="stockSvgChart">
      ${gridLines}
      ${volBars}
      <line x1="${padL}" y1="${entryY}" x2="${w - padR}" y2="${entryY}" stroke="#22c55e" stroke-width="1.2" stroke-dasharray="5,4"/>
      <line x1="${padL}" y1="${stopY}" x2="${w - padR}" y2="${stopY}" stroke="#ef4444" stroke-width="1.2" stroke-dasharray="5,4"/>
      <path d="${linePath("sma200")}" fill="none" stroke="#f59e0b" stroke-width="1.5"/>
      <path d="${linePath("sma150")}" fill="none" stroke="#a855f7" stroke-width="1.4"/>
      <path d="${linePath("sma50")}" fill="none" stroke="#38bdf8" stroke-width="1.5"/>
      <path d="${linePath("close")}" fill="none" stroke="#e2e8f0" stroke-width="1.9"/>
      <line id="crosshairX" x1="0" y1="${padT}" x2="0" y2="${h - padB}" stroke="#64748b" stroke-dasharray="2,2" visibility="hidden"/>
    </svg>
  `;

  const svg = document.getElementById("stockSvgChart");
  const crosshair = document.getElementById("crosshairX");
  const readout = document.getElementById("chartHoverInfo");
  svg.addEventListener("mousemove", (evt) => {
    const rect = svg.getBoundingClientRect();
    const relX = ((evt.clientX - rect.left) / rect.width) * w;
    const idx = Math.max(0, Math.min(points.length - 1, Math.round(((relX - padL) / (w - padL - padR)) * (points.length - 1))));
    const pt = points[idx];
    const cx = xAt(idx);
    crosshair.setAttribute("x1", cx);
    crosshair.setAttribute("x2", cx);
    crosshair.setAttribute("visibility", "visible");
    readout.textContent = `${pt.date} · C ₹${pt.close} · H ₹${pt.high} · L ₹${pt.low} · 50D ₹${pt.sma50 ?? "—"} · 200D ₹${pt.sma200 ?? "—"}`;
  });
}

async function startScan() {
  const payload = {
    min_mcap_cr: Number(document.getElementById("cfgMinMcap").value),
    capital: Number(document.getElementById("cfgCapital").value),
    risk_pct: Number(document.getElementById("cfgRiskPct").value) / 100.0,
    max_pos_pct: Number(document.getElementById("cfgMaxPosPct").value) / 100.0,
    min_tt_score: Number(document.getElementById("cfgMinTT").value),
    enrich_screener: document.getElementById("cfgScreener").checked,
  };
  els.launchScanBtn.disabled = true;
  els.scanConfigPanel.classList.add("hidden");
  els.scanProgressBar.classList.remove("hidden");

  try {
    const job = await fetchJSON("/api/scans", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    pollScanJob(job.job_id);
  } catch (err) {
    els.launchScanBtn.disabled = false;
    els.progressStage.textContent = "ERROR";
    els.progressMsg.textContent = err.message;
  }
}

function pollScanJob(jobId) {
  if (state.pollTimer) clearInterval(state.pollTimer);
  state.pollTimer = setInterval(async () => {
    try {
      const job = await fetchJSON(`/api/scans/${jobId}`);
      els.progressStage.textContent = job.stage.toUpperCase();
      els.progressMsg.textContent = job.message;
      els.progressPct.textContent = `${job.progress_pct}%`;
      els.progressFill.style.width = `${job.progress_pct}%`;
      if (job.status === "completed") {
        clearInterval(state.pollTimer);
        els.launchScanBtn.disabled = false;
        await loadRuns(job.run_id);
      } else if (job.status === "failed") {
        clearInterval(state.pollTimer);
        els.launchScanBtn.disabled = false;
        els.progressMsg.textContent = `Scan failed: ${job.error}`;
      }
    } catch (err) {
      clearInterval(state.pollTimer);
      els.launchScanBtn.disabled = false;
    }
  }, 1500);
}

async function runSimulator() {
  const payload = {
    capital: Number(document.getElementById("simCapital").value),
    risk_pct: Number(document.getElementById("simRiskPct").value) / 100.0,
    max_pos_pct: Number(document.getElementById("simCapPct").value) / 100.0,
    entry_pivot: Number(document.getElementById("simEntry").value),
    stop_loss: Number(document.getElementById("simStop").value),
  };
  const out = document.getElementById("simResults");
  try {
    const res = await fetchJSON("/api/trade-plan/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const tiles = [
      ["Recommended Shares", `${res.recommended_shares} (Risk ${res.risk_shares} / Cap ${res.cap_shares})`],
      ["Position Value", `${fmtInr(res.position_value, 0)} (${(res.weight_pct * 100).toFixed(1)}%)`],
      ["Stop Distance", `${fmtInr(res.stop_dist, 2)} (${(res.stop_pct * 100).toFixed(2)}%)`],
      ["Actual Risk (₹)", `${fmtInr(res.actual_risk_amt, 0)} / ${fmtInr(res.max_risk_amt, 0)}`],
      ["1R Breakeven", fmtInr(res.breakeven_1r, 2)],
      ["2R Target (50% Exit)", fmtInr(res.target_2r, 2)],
      ["3R Target (Trail 21-EMA)", fmtInr(res.target_3r, 2)],
    ];
    out.innerHTML = tiles.map(([k, v]) => `<div class="stat-tile"><span>${k}</span><strong>${v}</strong></div>`).join("");
  } catch (err) {
    out.innerHTML = `<div class="stat-tile"><span>Error</span><strong class="neg">${err.message}</strong></div>`;
  }
}

function wireEvents() {
  els.toggleConfigBtn.addEventListener("click", () => els.scanConfigPanel.classList.toggle("hidden"));
  els.launchScanBtn.addEventListener("click", startScan);
  els.runSelect.addEventListener("change", (e) => e.target.value && loadRunData(e.target.value));
  els.exportExcelBtn.addEventListener("click", () => state.currentRunId && (window.location.href = `/api/runs/${state.currentRunId}/export/excel`));
  els.exportCsvBtn.addEventListener("click", () => state.currentRunId && (window.location.href = `/api/runs/${state.currentRunId}/export/csv`));

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.activeTab = btn.dataset.tab;
      const isSim = state.activeTab === "simulator";
      els.tableSection.classList.toggle("hidden", isSim);
      els.simulatorSection.classList.toggle("hidden", !isSim);
      if (isSim) runSimulator();
      else renderTable();
    });
  });

  [els.searchInput, els.capTierFilter, els.gradeFilter, els.vcpOnlyFilter].forEach((el) => {
    el.addEventListener("input", renderTable);
    el.addEventListener("change", renderTable);
  });

  document.querySelectorAll("th[data-sort]").forEach((th) => {
    th.addEventListener("click", () => {
      const col = th.dataset.sort;
      if (state.sortBy === col) state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
      else { state.sortBy = col; state.sortDir = "desc"; }
      renderTable();
    });
  });

  els.closeModalBtn.addEventListener("click", () => els.detailModal.classList.add("hidden"));
  els.detailModal.addEventListener("click", (e) => e.target === els.detailModal && els.detailModal.classList.add("hidden"));
  document.getElementById("simRunBtn").addEventListener("click", runSimulator);
  document.getElementById("loadToSimBtn").addEventListener("click", () => {
    if (!state.selectedStock) return;
    document.getElementById("simEntry").value = state.selectedStock.entry_pivot;
    document.getElementById("simStop").value = state.selectedStock.stop_loss;
    if (state.summary) {
      document.getElementById("simCapital").value = state.summary.capital;
      document.getElementById("simRiskPct").value = (state.summary.risk_pct * 100).toFixed(2);
      document.getElementById("simCapPct").value = (state.summary.max_pos_pct * 100).toFixed(1);
    }
    els.detailModal.classList.add("hidden");
    document.querySelector('.tab-btn[data-tab="simulator"]').click();
  });
}

wireEvents();
loadRuns();
runSimulator();
