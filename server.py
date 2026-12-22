import os
import hmac
from datetime import datetime, timezone
from typing import Any

import httpx
from fastmcp import FastMCP
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.routing import Route

BASE_URL = "https://fapi.binance.com"
MCP_API_KEY = os.getenv("MCP_API_KEY", "")
HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "15"))

mcp = FastMCP(
    name="Binance USDT-M Futures Market Data",
    instructions=(
        "Read-only market data from Binance USDⓈ-M Futures. "
        "Use closed candles for confirmed structure; the last candle may be open."
    ),
)

async def binance_get(path: str, params: dict[str, Any]) -> Any:
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        response = await client.get(f"{BASE_URL}{path}", params=params)
        response.raise_for_status()
        return response.json()

@mcp.tool()
async def get_klines(
    symbol: str,
    interval: str,
    limit: int = 200,
) -> dict:
    """Get Binance Futures OHLCV candles. Intervals: 15m, 1h, 4h, 1d. Includes open/close timestamps and taker-buy volume when available."""
    symbol = symbol.upper().strip()
    interval = interval.strip()
    allowed = {"1m","3m","5m","15m","30m","1h","2h","4h","6h","8h","12h","1d"}
    if interval not in allowed:
        raise ValueError(f"Unsupported interval. Allowed: {sorted(allowed)}")
    if not symbol.endswith("USDT"):
        raise ValueError("Only USDT-M symbols are supported, e.g. BTCUSDT.")
    limit = max(1, min(int(limit), 500))
    rows = await binance_get("/fapi/v1/klines", {
        "symbol": symbol, "interval": interval, "limit": limit
    })
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    candles = []
    for r in rows:
        candles.append({
            "open_time": r[0],
            "open": r[1], "high": r[2], "low": r[3], "close": r[4],
            "volume": r[5],
            "close_time": r[6],
            "quote_volume": r[7],
            "trade_count": r[8],
            "taker_buy_base_volume": r[9],
            "taker_buy_quote_volume": r[10],
            "is_closed": int(r[6]) < now_ms,
        })
    return {
        "source": "Binance USDⓈ-M Futures",
        "symbol": symbol,
        "interval": interval,
        "count": len(candles),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "candles": candles,
    }

@mcp.tool()
async def get_ticker(symbol: str) -> dict:
    """Get 24-hour ticker statistics for one USDT-M futures symbol."""
    symbol = symbol.upper().strip()
    data = await binance_get("/fapi/v1/ticker/24hr", {"symbol": symbol})
    return {"source": "Binance USDⓈ-M Futures", "data": data}

@mcp.tool()
async def get_open_interest(symbol: str) -> dict:
    """Get current open interest for one USDT-M futures symbol."""
    symbol = symbol.upper().strip()
    data = await binance_get("/fapi/v1/openInterest", {"symbol": symbol})
    return {"source": "Binance USDⓈ-M Futures", "data": data}

@mcp.tool()
async def get_funding_rate(symbol: str, limit: int = 10) -> dict:
    """Get recent funding-rate history for one USDT-M futures symbol."""
    symbol = symbol.upper().strip()
    limit = max(1, min(int(limit), 100))
    data = await binance_get("/fapi/v1/fundingRate", {
        "symbol": symbol, "limit": limit
    })
    return {"source": "Binance USDⓈ-M Futures", "data": data}

@mcp.tool()
async def get_top_symbols(limit: int = 30) -> dict:
    """Rank currently trading USDT perpetual contracts by 24h quote volume."""
    limit = max(1, min(int(limit), 100))
    exchange_info, tickers = await __get_universe()
    perpetuals = {
        s["symbol"] for s in exchange_info.get("symbols", [])
        if s.get("contractType") == "PERPETUAL"
        and s.get("quoteAsset") == "USDT"
        and s.get("status") == "TRADING"
    }
    ranked = [
        t for t in tickers
        if t.get("symbol") in perpetuals
    ]
    ranked.sort(key=lambda x: float(x.get("quoteVolume", 0)), reverse=True)
    return {
        "source": "Binance USDⓈ-M Futures",
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "symbols": ranked[:limit],
    }

async def __get_universe():
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
        a, b = await client.get(f"{BASE_URL}/fapi/v1/exchangeInfo"), await client.get(f"{BASE_URL}/fapi/v1/ticker/24hr")
        a.raise_for_status()
        b.raise_for_status()
        return a.json(), b.json()

async def health(request):
    return JSONResponse({"status": "ok", "service": "binance-futures-mcp"})

app = mcp.http_app(path="/mcp")
app.routes.append(Route("/health", health, methods=["GET"]))

@app.middleware("http")
async def protect_mcp(request, call_next):
    # Health checks stay public; protect the MCP endpoint with a bearer token.
    if request.url.path.startswith("/mcp") and MCP_API_KEY:
        supplied = request.headers.get("authorization", "")
        expected = f"Bearer {MCP_API_KEY}"
        if not hmac.compare_digest(supplied, expected):
            return PlainTextResponse("Unauthorized", status_code=401)
    return await call_next(request)
