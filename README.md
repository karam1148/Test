# 📈 Live Stock Tracker (Buy / Sell / Stop-Loss)

NSE / BSE / US stocks ki live tracking + automatic **Buy/Sell signal**, **Stop-Loss**, **Targets**, **Trailing SL** aur **position size**.

## Run kaise karein
```bash
pip install -r requirements.txt
streamlit run app.py
```
Browser mein `http://localhost:8501` khulega. Sidebar mein watchlist daalo (e.g. `RELIANCE, TCS, SBIN`), timeframe chuno — page apne aap refresh hota rahega.

## AI-Market Web App (naya dashboard)
```bash
pip install -r requirements.txt
uvicorn server:app --reload          # live Yahoo data  → http://localhost:8000
DATA_SOURCE=demo uvicorn server:app  # offline demo data (UI pe DEMO banner dikhega)
```
- Search box: koi bhi NSE symbol (RELIANCE, TATASTEEL, JPL…) → price, BUY/SELL/WAIT signal, Entry/SL/Targets, risk-based qty
- Chart: candles + volume + EMA20/50/200 + SuperTrend + SL/Target lines (checkbox se on/off), RSI aur MACD panes
- "Kyun ye signal?" — har indicator ka bullish/bearish vote + current values
- Meri Position: buy price + qty → HOLD / BOOK PARTIAL / EXIT
- Watchlist scanner: kai stocks ek saath, row click → detail. Auto refresh 15/30/60s
- API: `/api/analysis/{symbol}?interval=1d`, `/api/scan?symbols=A,B`, `/api/meta`
- Chart library (TradingView Lightweight Charts 4.2.0, Apache-2.0) `web/vendor/` mein bundled hai — CDN ki zaroorat nahi

## Web par deploy (public URL)
**Render (free, sabse aasaan):**
1. https://render.com par GitHub se sign up karo
2. *New → Blueprint* → ye repo chuno, branch `ccr-4c87c480-ipv33t` (ya merge ke baad `main`)
3. Render `render.yaml` padh kar khud build + deploy karega → `https://ai-market-xxxx.onrender.com`

Free plan 15 min idle ke baad so jaata hai; pehli request ~30–60s leti hai.

**Koi bhi Docker host (Railway, Fly.io, Google Cloud Run, VPS):** `Dockerfile` ready hai — `docker build -t ai-market . && docker run -p 8000:8000 ai-market`.
Railway/Heroku-style hosts `Procfile` use karte hain. Sab `requirements-web.txt` (halki dependencies) install karte hain.

Note: cloud servers se Yahoo Finance kabhi-kabhi rate-limit (HTTP 429) karta hai; tab kuch der baad data aayega.

## AI-Market (NSE connector version) — claude.ai artifact
`artifact/ai-market-nse.html` claude.ai par Artifact ke roop mein chalta hai aur viewer ke **NSE MCP connectors**
(`nse-bhavcopy`, `cm-market`) se seedha data leta hai — koi server ya API key nahi chahiye.
- History: `get_stock_history` (3 × 3 mahine daily OHLCV), split/bonus adjust via `get_corporate_actions`
- Live: `cm_get_stock_quote` (har 60s, aaj ki candle update), `cm_get_index_quote` (NIFTY 50 / BANK / VIX), `nse_get_market_movers`
- Signal engine JS mein port kiya gaya hai, rules `tracker/signals.py` jaise hi (same output verified)
- Sirf daily timeframe (connector intraday candles nahi deta)

## Streamlit app (purana) — kya milta hai
- **Watchlist scanner** — har stock ka signal (STRONG BUY / BUY / WAIT / SELL / STRONG SELL), SL, targets ek table mein
- **Chart** — Candles + EMA 20/50/200 + SuperTrend + RSI + MACD, SL/Target lines ke saath
- **Trade plan** — kitne shares lene hain taaki SL hit hone par sirf aapka chuna hua % (default 1%) capital jaaye
- **Meri Position** — apna buy price + qty daalo → HOLD / BOOK PARTIAL / BOOK PROFIT / EXIT advice + P&L

## Strategy logic (`tracker/signals.py`)
| Vote (+1 / −1) | Bullish jab |
|---|---|
| Price vs EMA20 | Price > EMA20 |
| EMA20 vs EMA50 | EMA20 > EMA50 |
| MACD histogram | > 0 |
| RSI | > 55 (bearish < 45) |
| SuperTrend (10, 3) | Uptrend |
| Price vs EMA200 | Price > EMA200 |

Score ≥ 4 STRONG BUY · ≥ 2 BUY · ≤ −2 SELL · ≤ −4 STRONG SELL · baaki WAIT

- **Stop-Loss** = Entry − 1.5 × ATR(14) (short ke liye +)
- **Target 1** = 1.5R, **Target 2** = 3R (R = entry − SL)
- **Exit rule:** T1 pe 50% book, SL ko entry (cost) pe le aao; baaki T2 ya SuperTrend trailing SL tak hold

## Timeframe guide
- Intraday: `5m` / `15m` · Swing (days–weeks): `1h` / `1d`

## Limitations (zaroor padhein)
- Data Yahoo Finance se aata hai — free hai lekin **kuch minute delayed** ho sakta hai. Tick-by-tick real-time ke liye broker API (Zerodha Kite Connect, Upstox, Angel SmartAPI) lagani padegi — `tracker/data.py` ka `fetch()` replace karna kaafi hai.
- Indicator-based signals sideways market mein galat (whipsaw) de sakte hain. Koi bhi strategy 100% accurate nahi hoti.
- Ye educational tool hai, SEBI-registered investment advice nahi. Pehle paper-trading karke test karein.

## NSE connector se analysis (official NSE data)
Claude ke saath chat mein NSE MCP connector (`nse-bhavcopy`, `cm-market`) se official NSE data aata hai:
- `get_stock_history` → daily OHLCV (har call 3 mahine; EMA200 ke liye 200+ din chahiye)
- `cm_get_stock_quote` → live LTP (market hours 09:15–15:30 IST mein har minute update hota hai)

Claude se poochho *"RELIANCE ka signal batao"* — Claude data fetch karke ye chalayega:
```bash
python analyze_nse.py history.json --quote quote.json --capital 100000 --risk 1
python analyze_nse.py history.csv --buy-price 1300 --qty 20    # apni holding check
```
`history.json` = `get_stock_history` ka response (ek ya kai chunks ki list), ya CSV `date,open,high,low,close,volume`.
T0/odd-lot series rows apne aap hata di jaati hain. NSE prices unadjusted hain — split/bonus ke aas-paas ka data use karne se pehle `get_corporate_actions` check karein.

Note: ye connector Claude ke through chalta hai; Streamlit app (`app.py`) khud Yahoo Finance use karta hai.

## Tests
```bash
pip install pytest && python -m pytest -q tests
```
