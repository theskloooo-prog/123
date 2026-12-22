# Binance Futures MCP — Render

Read-only MCP server for Binance USDⓈ-M Futures market data. It does not place orders and does not need Binance API keys.

## Tools
- `get_klines(symbol, interval, limit)` — OHLCV, quote volume, trade count, taker-buy volume and closed/open candle flag.
- `get_ticker(symbol)` — 24h ticker.
- `get_open_interest(symbol)` — current open interest.
- `get_funding_rate(symbol, limit)` — recent funding history.
- `get_top_symbols(limit)` — highest 24h quote-volume USDT perpetual contracts.

## Deploy on Render
1. Create a GitHub repository and upload the contents of this folder to its root.
2. In Render, choose **New → Blueprint**, connect that GitHub repository, and deploy the `render.yaml`.
3. Render creates `MCP_API_KEY` automatically. Copy its value from the service's Environment page and keep it private.
4. After deployment, test `https://YOUR-SERVICE.onrender.com/health`; it should return `{"status":"ok",...}`.
5. MCP endpoint: `https://YOUR-SERVICE.onrender.com/mcp`.
6. Keep the service private to your account/workflow. Do not publish the bearer token in chat, source files, screenshots, or GitHub.

## Local test
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export MCP_API_KEY='replace-with-a-long-random-secret'
uvicorn app.server:app --host 127.0.0.1 --port 8000
```
Then use an MCP client with Streamable HTTP at `http://127.0.0.1:8000/mcp` and header `Authorization: Bearer <MCP_API_KEY>`.

## Candle handling
The server labels each candle with `is_closed`. Analysis that confirms BOS/CHOCH/FVG must use closed candles only. The currently forming candle may be used for live context but not as a confirmed structure break.

## Notes
- Binance public market-data endpoints are used; no trading permissions or API key are needed.
- Render may charge for an always-on web service depending on plan and current pricing.
- This repository is only the data server. The ChatGPT plugin must separately be configured with the deployed MCP endpoint and bearer-token authentication, then tested in the target ChatGPT environment.
