/* AI-Market dashboard: fetches /api/analysis and renders quote, signal, chart and indicators. */
const $ = (id) => document.getElementById(id);
const fmt = (x, d = 2) => (x === null || x === undefined ? "—" : Number(x).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }));
const store = {
  get: (k, d) => { try { return localStorage.getItem(k) ?? d; } catch { return d; } },
  set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* storage unavailable */ } },
};
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const cls = (action) => (action.includes("BUY") ? "buy" : action.includes("SELL") ? "sell" : "");

let current = store.get("symbol", "RELIANCE");
let timer = null;
let last = null;

// ---------- charts ----------
const css = getComputedStyle(document.documentElement);
const theme = () => ({
  layout: { background: { color: "transparent" }, textColor: css.getPropertyValue("--muted").trim() },
  grid: { vertLines: { color: css.getPropertyValue("--border").trim() }, horzLines: { color: css.getPropertyValue("--border").trim() } },
  timeScale: { timeVisible: true, secondsVisible: false },
  rightPriceScale: { borderVisible: false },
  autoSize: true,
});
const main = LightweightCharts.createChart($("chart"), theme());
const rsiChart = LightweightCharts.createChart($("rsi"), theme());
const macdChart = LightweightCharts.createChart($("macd"), theme());

const S = {
  candles: main.addCandlestickSeries(),
  volume: main.addHistogramSeries({ priceScaleId: "vol", priceFormat: { type: "volume" } }),
  ema20: main.addLineSeries({ color: "#1e88e5", lineWidth: 1, priceLineVisible: false, lastValueVisible: false }),
  ema50: main.addLineSeries({ color: "#fb8c00", lineWidth: 1, priceLineVisible: false, lastValueVisible: false }),
  ema200: main.addLineSeries({ color: "#8e24aa", lineWidth: 1, priceLineVisible: false, lastValueVisible: false }),
  st_up: main.addLineSeries({ color: "#2e7d32", lineWidth: 2, lineStyle: 2, priceLineVisible: false, lastValueVisible: false }),
  st_dn: main.addLineSeries({ color: "#c62828", lineWidth: 2, lineStyle: 2, priceLineVisible: false, lastValueVisible: false }),
  rsi: rsiChart.addLineSeries({ color: "#8d6e63", lineWidth: 1 }),
  macd: macdChart.addLineSeries({ color: "#1e88e5", lineWidth: 1 }),
  macd_sig: macdChart.addLineSeries({ color: "#fb8c00", lineWidth: 1 }),
  macd_hist: macdChart.addHistogramSeries({}),
};
main.priceScale("vol").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
S.rsi.createPriceLine({ price: 70, color: "#c62828", lineStyle: 2, title: "70" });
S.rsi.createPriceLine({ price: 30, color: "#2e7d32", lineStyle: 2, title: "30" });
let levelLines = [];

// keep the three panes scrolled together
const charts = [main, rsiChart, macdChart];
charts.forEach((c) => c.timeScale().subscribeVisibleLogicalRangeChange((r) => {
  if (!r) return;
  charts.filter((o) => o !== c).forEach((o) => o.timeScale().setVisibleLogicalRange(r));
}));

function visible(name) { return document.querySelector(`[data-ind="${name}"]`).checked; }

function drawChart(d, fit) {
  S.candles.setData(d.candles);
  S.volume.setData(visible("volume") ? d.candles.map((c) => ({ time: c.time, value: c.volume, color: c.close >= c.open ? "rgba(38,166,154,.4)" : "rgba(239,83,80,.4)" })) : []);
  for (const k of ["ema20", "ema50", "ema200"]) S[k].setData(visible(k) ? d.ind[k] : []);
  S.st_up.setData(visible("st") ? d.ind.st_up : []);
  S.st_dn.setData(visible("st") ? d.ind.st_dn : []);
  S.rsi.setData(d.ind.rsi);
  S.macd.setData(d.ind.macd);
  S.macd_sig.setData(d.ind.macd_sig);
  S.macd_hist.setData(d.ind.macd_hist.map((p) => ({ ...p, color: p.value >= 0 ? "rgba(38,166,154,.6)" : "rgba(239,83,80,.6)" })));

  levelLines.forEach((l) => S.candles.removePriceLine(l));
  levelLines = [];
  const s = d.signal;
  if (visible("levels")) {
    [[s.stop_loss, "SL", "#c62828"], [s.target1, "T1", "#2e7d32"], [s.target2, "T2", "#1b5e20"]].forEach(([p, t, c]) => {
      if (p != null) levelLines.push(S.candles.createPriceLine({ price: p, color: c, lineStyle: 2, title: t }));
    });
  }
  if (fit) charts.forEach((c) => c.timeScale().fitContent());
}

// ---------- panels ----------
function render(d, fit) {
  const s = d.signal, q = d.quote;
  $("sym").textContent = `${d.symbol} · ${d.interval}`;
  $("price").textContent = "₹" + fmt(q.price);
  $("chg").innerHTML = `<span class="${q.change >= 0 ? "pos" : "neg"}">${q.change >= 0 ? "▲" : "▼"} ${fmt(q.change)} (${fmt(q.change_pct)}%)</span>`;
  $("action").textContent = s.action;
  $("action").className = "action " + cls(s.action);
  $("entry").textContent = fmt(s.entry);
  $("sl").textContent = fmt(s.stop_loss);
  $("t1").textContent = fmt(s.target1);
  $("t2").textContent = fmt(s.target2);
  $("trail").textContent = fmt(s.trailing_sl);
  $("qty").textContent = s.entry ? d.qty : "—";

  $("score").innerHTML = `Score <b>${s.score} / 6</b> — ${s.action === "WAIT" ? "trend clear nahi, abhi trade mat lo" : s.action.includes("BUY") ? "bullish trend" : "bearish trend"}`;
  $("reasons").innerHTML = s.reasons.map((r) => `<li>${r}</li>`).join("");
  $("warnings").innerHTML = s.warnings.map((w) => `<li>${w}</li>`).join("");
  const L = d.last;
  $("indvals").innerHTML = [["EMA20", L.EMA20], ["EMA50", L.EMA50], ["EMA200", L.EMA200], ["RSI", L.RSI],
    ["MACD / Signal", `${fmt(L.MACD)} / ${fmt(L.MACD_SIG)}`], ["ATR", L.ATR], ["SuperTrend", L.ST]]
    .map(([k, v]) => `<tr><td>${k}</td><td>${typeof v === "number" ? fmt(v) : v}</td></tr>`).join("");

  if (d.position) {
    const p = d.position;
    $("posout").innerHTML = `<div class="action ${p.advice === "HOLD" ? "" : p.advice === "EXIT" ? "sell" : "buy"}">${p.advice}</div>
      <p>${p.why}</p><table class="kv">
      <tr><td>P&amp;L</td><td class="${p.pnl >= 0 ? "pos" : "neg"}">₹${fmt(p.pnl, 0)} (${fmt(p.pnl_pct)}%)</td></tr>
      <tr><td>Stop Loss (trail)</td><td>${fmt(p.stop_loss)}</td></tr>
      <tr><td>Targets</td><td>${fmt(p.target1)} / ${fmt(p.target2)}</td></tr></table>`;
  }
  $("market").textContent = d.market_open ? "🟢 NSE open" : "🔴 NSE closed";
  $("updated").textContent = "· updated " + d.updated.slice(11, 19) + " IST";
  $("demo").hidden = d.source !== "demo";
  drawChart(d, fit);
}

async function load(sym, fit = false) {
  const params = new URLSearchParams({ interval: $("interval").value, capital: $("cap").value, risk: $("risk").value });
  if (+$("bp").value > 0 && +$("bq").value > 0) { params.set("buy_price", $("bp").value); params.set("qty", $("bq").value); }
  try {
    const r = await fetch(`/api/analysis/${encodeURIComponent(sym)}?${params}`);
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || r.statusText);
    $("error").hidden = true;
    if (fit) $("posout").innerHTML = "";
    current = sym; store.set("symbol", sym); last = d;
    render(d, fit);
  } catch (e) {
    $("error").textContent = "Error: " + e.message;
    $("error").hidden = false;
  }
}

async function scan() {
  const list = $("wlin").value;
  store.set("watchlist", list);
  const r = await fetch(`/api/scan?${new URLSearchParams({ symbols: list, interval: $("interval").value })}`);
  const d = await r.json();
  $("scan").innerHTML = `<thead><tr><th>Symbol</th><th>Price</th><th>Chg %</th><th>Signal</th><th>Score</th><th>RSI</th><th>SL</th><th>T1</th><th>T2</th></tr></thead><tbody>` +
    d.rows.map((x) => x.error
      ? `<tr><td>${esc(x.symbol)}</td><td colspan="8" class="neg">${esc(x.error)}</td></tr>`
      : `<tr data-sym="${esc(x.symbol)}"><td>${esc(x.symbol)}</td><td>${fmt(x.price)}</td><td class="${x.change_pct >= 0 ? "pos" : "neg"}">${fmt(x.change_pct)}</td>
         <td><span class="pill ${cls(x.action)}">${x.action}</span></td><td>${x.score}</td><td>${fmt(x.rsi, 1)}</td>
         <td>${fmt(x.stop_loss)}</td><td>${fmt(x.target1)}</td><td>${fmt(x.target2)}</td></tr>`).join("") + "</tbody>";
}

function schedule() {
  clearInterval(timer);
  const sec = +$("refresh").value;
  store.set("refresh", sec);
  if (sec > 0) timer = setInterval(() => { load(current); if ($("scan").rows.length) scan(); }, sec * 1000);
}

// ---------- wiring ----------
$("search").addEventListener("submit", (e) => { e.preventDefault(); $("bp").value = $("bq").value = ""; load($("q").value.trim().toUpperCase(), true); });
$("interval").addEventListener("change", () => { store.set("interval", $("interval").value); load(current, true); scan(); });
$("refresh").addEventListener("change", schedule);
$("pos").addEventListener("submit", (e) => { e.preventDefault(); load(current); });
$("wl").addEventListener("submit", (e) => { e.preventDefault(); scan(); });
$("scan").addEventListener("click", (e) => { const tr = e.target.closest("tr[data-sym]"); if (tr) { $("q").value = tr.dataset.sym; load(tr.dataset.sym, true); } });
document.querySelectorAll("[data-ind]").forEach((el) => el.addEventListener("change", () => last && drawChart(last, false)));
["cap", "risk"].forEach((id) => $(id).addEventListener("change", () => load(current)));

(async function init() {
  const m = await (await fetch("/api/meta")).json();
  $("symbols").innerHTML = m.symbols.map((s) => `<option value="${s}">`).join("");
  $("interval").innerHTML = m.intervals.map((i) => `<option>${i}</option>`).join("");
  $("interval").value = store.get("interval", "1d");
  $("refresh").value = store.get("refresh", "30");
  $("wlin").value = store.get("watchlist", "RELIANCE, TCS, INFY, HDFCBANK, SBIN, TATASTEEL, ITC");
  $("demo").hidden = m.source !== "demo";
  $("q").value = current;
  await load(current, true);
  scan();
  schedule();
})();
