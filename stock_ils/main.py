from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from .cache import get_stock_prices, get_exchange_rates
import uvicorn

app = FastAPI(title="Stock ILS")

HTML_PAGE = """<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<title>Stock Price in ₪</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: system-ui, sans-serif; background: #0d1117; color: #c9d1d9; }
  .controls { display: flex; gap: 12px; align-items: center; padding: 20px 24px; }
  input, select, button {
    background: #161b22; border: 1px solid #30363d; color: #c9d1d9;
    padding: 8px 14px; border-radius: 6px; font-size: 15px;
  }
  button { background: #238636; border-color: #238636; color: #fff; cursor: pointer; font-weight: 600; }
  button:hover { background: #2ea043; }
  button:disabled { opacity: 0.5; cursor: wait; }
  #chart { width: 100%; height: calc(100vh - 80px); }
  .info { color: #8b949e; font-size: 13px; margin-left: auto; }
</style>
</head><body>
<div class="controls">
  <input id="ticker" value="FROG" placeholder="Ticker (e.g. FROG, AAPL)" style="width:160px"
         onkeydown="if(event.key==='Enter')loadData()">
  <select id="period">
    <option value="6mo">6 Months</option>
    <option value="1y" selected>1 Year</option>
    <option value="2y">2 Years</option>
    <option value="5y">5 Years</option>
    <option value="max">Max</option>
  </select>
  <button id="btn" onclick="loadData()">Load</button>
  <span class="info">Price = USD close × USD/ILS rate per day</span>
</div>
<div id="chart"></div>
<script>
async function loadData() {
  const ticker = document.getElementById('ticker').value.trim().toUpperCase();
  const period = document.getElementById('period').value;
  const btn = document.getElementById('btn');
  if (!ticker) return;
  btn.disabled = true; btn.textContent = 'Loading...';
  try {
    const r = await fetch(`/api/prices?ticker=${ticker}&period=${period}`);
    const data = await r.json();
    if (data.error) { alert(data.error); return; }

    const traces = [
      {
        x: data.dates, y: data.ils_prices, name: `${ticker} (₪)`,
        type: 'scatter', mode: 'lines', line: {color: '#58a6ff', width: 2},
        hovertemplate: '%{x}<br>₪%{y:.2f}<extra></extra>'
      },
      {
        x: data.dates, y: data.usd_prices, name: `${ticker} ($)`,
        type: 'scatter', mode: 'lines', yaxis: 'y2',
        line: {color: '#f0883e', width: 1.5, dash: 'dot'},
        hovertemplate: '%{x}<br>$%{y:.2f}<extra></extra>'
      },
      {
        x: data.dates, y: data.rates, name: 'USD/ILS rate',
        type: 'scatter', mode: 'lines', yaxis: 'y3', visible: 'legendonly',
        line: {color: '#8b949e', width: 1},
        hovertemplate: '%{x}<br>₪%{y:.4f}/$<extra></extra>'
      }
    ];
    const layout = {
      title: {text: `${ticker} Closing Price in Israeli Shekels`, font: {color:'#c9d1d9', size:18}},
      paper_bgcolor: '#0d1117', plot_bgcolor: '#0d1117',
      font: {color: '#8b949e'},
      xaxis: {gridcolor:'#21262d', rangeslider: {visible: true}, type: 'date'},
      yaxis: {title:'₪ ILS', gridcolor:'#21262d', side:'left', titlefont:{color:'#58a6ff'}, tickfont:{color:'#58a6ff'}},
      yaxis2: {title:'$ USD', overlaying:'y', side:'right', titlefont:{color:'#f0883e'}, tickfont:{color:'#f0883e'}, showgrid:false},
      yaxis3: {title:'Rate', overlaying:'y', side:'right', position:0.95, showgrid:false, visible:false},
      legend: {bgcolor:'transparent', font:{color:'#c9d1d9'}},
      hovermode: 'x unified',
      margin: {t:50, b:40, l:60, r:60}
    };
    Plotly.newPlot('chart', traces, layout, {responsive:true, scrollZoom:true});
  } catch(e) { alert('Error: ' + e.message); }
  finally { btn.disabled = false; btn.textContent = 'Load'; }
}
loadData();
</script>
</body></html>"""


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTML_PAGE


@app.get("/api/prices")
async def prices(ticker: str = "FROG", period: str = "1y"):
    stock = get_stock_prices(ticker, period)
    if not stock:
        return {"error": f"No data found for ticker '{ticker}'"}

    rates_list = get_exchange_rates(period)
    if not rates_list:
        return {"error": "Could not fetch USD/ILS exchange rate"}

    rate_map = {r["date"]: r["usd_ils"] for r in rates_list}

    dates, ils_prices, usd_prices, rates = [], [], [], []
    for s in stock:
        d = s["date"]
        # Find closest rate (same day or most recent before)
        r = rate_map.get(d)
        if not r:
            # Find nearest previous date with a rate
            sorted_rate_dates = sorted(rate_map.keys())
            prev = [rd for rd in sorted_rate_dates if rd <= d]
            if prev:
                r = rate_map[prev[-1]]
            else:
                continue
        dates.append(d)
        usd_prices.append(round(s["close_usd"], 2))
        ils_prices.append(round(s["close_usd"] * r, 2))
        rates.append(round(r, 4))

    return {"dates": dates, "ils_prices": ils_prices, "usd_prices": usd_prices, "rates": rates}


def run():
    print("Starting stock-ils on http://localhost:8453")
    uvicorn.run(app, host="0.0.0.0", port=8453)


if __name__ == "__main__":
    run()
