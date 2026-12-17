"""
tools — the real-world data tools every framework demo shares.

Two external APIs power the Stock Research Team:

    Finnhub  (https://finnhub.io)  — live market data:
        get_stock_quote            current price / day range / change
        get_company_profile        name, industry, market cap, IPO date
        get_basic_financials       P/E, margins, growth, 52-week range …
        get_analyst_recommendations  buy/hold/sell counts, last 3 months

    Tavily   (https://tavily.com) — web search:
        search_stock_news          recent news headlines + snippets

Design notes
------------
* Every tool takes simple string args and returns a formatted STRING.
  LLMs consume text, so returning pre-formatted, labeled text (instead of
  raw JSON blobs) gives noticeably better downstream analysis.
* These are deliberately plain Python functions with type hints and
  docstrings. Each framework file wraps them in its own tool format:
      LangGraph  → called directly inside graph nodes
      CrewAI     → @tool decorator
      AutoGen    → register_function()
      OpenAI SDK → @function_tool decorator
  Keeping one canonical implementation makes the comparison fair.
* All requests use a shared timeout and raise a readable RuntimeError on
  failure so agents can report tool errors instead of crashing.
"""

import requests

from common.config import FINNHUB_API_KEY, TAVILY_API_KEY

FINNHUB_BASE = "https://finnhub.io/api/v1"
TAVILY_SEARCH_URL = "https://api.tavily.com/search"
TIMEOUT = 20  # seconds — generous enough for slow API days


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _finnhub_get(endpoint: str, **params) -> dict:
    """Call a Finnhub REST endpoint and return parsed JSON."""
    params["token"] = FINNHUB_API_KEY
    resp = requests.get(f"{FINNHUB_BASE}/{endpoint}", params=params, timeout=TIMEOUT)
    if resp.status_code == 401:
        raise RuntimeError("Finnhub rejected the API key (401). Check FINNHUB_API_KEY in .env.")
    if resp.status_code == 429:
        raise RuntimeError("Finnhub rate limit hit (429). Wait a minute and retry.")
    resp.raise_for_status()
    return resp.json()


def _fmt_big_number(value) -> str:
    """Format 1234.5 (Finnhub reports market cap in $M) as a human string."""
    if value in (None, 0, ""):
        return "n/a"
    value = float(value)
    if value >= 1_000_000:  # $M → $T
        return f"${value / 1_000_000:.2f}T"
    if value >= 1_000:      # $M → $B
        return f"${value / 1_000:.2f}B"
    return f"${value:.0f}M"


# ---------------------------------------------------------------------------
# Finnhub tools (market data)
# ---------------------------------------------------------------------------

def get_stock_quote(ticker: str) -> str:
    """Get the real-time quote for a stock ticker: current price, day change,
    day high/low, open, and previous close."""
    q = _finnhub_get("quote", symbol=ticker.upper())
    if not q.get("c"):  # Finnhub returns c=0 for unknown symbols
        return f"No quote data found for '{ticker}'. Is the ticker symbol correct?"
    return (
        f"Real-time quote for {ticker.upper()}:\n"
        f"  Current price: ${q['c']:.2f}\n"
        f"  Day change: {q['d']:+.2f} ({q['dp']:+.2f}%)\n"
        f"  Day range: ${q['l']:.2f} - ${q['h']:.2f}\n"
        f"  Open: ${q['o']:.2f} | Previous close: ${q['pc']:.2f}"
    )


def get_company_profile(ticker: str) -> str:
    """Get the company profile for a ticker: name, exchange, industry,
    market capitalization, IPO date, and website."""
    p = _finnhub_get("stock/profile2", symbol=ticker.upper())
    if not p:
        return f"No company profile found for '{ticker}'."
    return (
        f"Company profile for {ticker.upper()}:\n"
        f"  Name: {p.get('name', 'n/a')}\n"
        f"  Exchange: {p.get('exchange', 'n/a')} | Country: {p.get('country', 'n/a')}\n"
        f"  Industry: {p.get('finnhubIndustry', 'n/a')}\n"
        f"  Market cap: {_fmt_big_number(p.get('marketCapitalization'))}\n"
        f"  Shares outstanding: {p.get('shareOutstanding', 'n/a')}M\n"
        f"  IPO date: {p.get('ipo', 'n/a')} | Website: {p.get('weburl', 'n/a')}"
    )


def get_basic_financials(ticker: str) -> str:
    """Get key financial metrics for a ticker: valuation (P/E, P/S),
    profitability (margins, ROE), growth rates, and 52-week price range."""
    data = _finnhub_get("stock/metric", symbol=ticker.upper(), metric="all")
    m = data.get("metric", {})
    if not m:
        return f"No financial metrics found for '{ticker}'."

    def metric(key, suffix=""):
        v = m.get(key)
        return f"{v:.2f}{suffix}" if isinstance(v, (int, float)) else "n/a"

    return (
        f"Key financial metrics for {ticker.upper()}:\n"
        f"  Valuation: P/E (TTM) {metric('peTTM')} | P/S (TTM) {metric('psTTM')} "
        f"| P/B {metric('pb')}\n"
        f"  Profitability: gross margin {metric('grossMarginTTM', '%')} "
        f"| net margin {metric('netProfitMarginTTM', '%')} | ROE {metric('roeTTM', '%')}\n"
        f"  Growth: revenue growth (TTM YoY) {metric('revenueGrowthTTMYoy', '%')} "
        f"| EPS growth (TTM YoY) {metric('epsGrowthTTMYoy', '%')}\n"
        f"  52-week range: ${metric('52WeekLow')} - ${metric('52WeekHigh')}\n"
        f"  Beta: {metric('beta')} | Dividend yield: {metric('currentDividendYieldTTM', '%')}"
    )


def get_analyst_recommendations(ticker: str) -> str:
    """Get Wall Street analyst recommendation trends for a ticker
    (strong buy / buy / hold / sell / strong sell counts, most recent months)."""
    recs = _finnhub_get("stock/recommendation", symbol=ticker.upper())
    if not recs:
        return f"No analyst recommendations found for '{ticker}'."
    lines = [f"Analyst recommendation trends for {ticker.upper()}:"]
    for r in recs[:3]:  # most recent 3 months
        lines.append(
            f"  {r['period']}: strong buy {r['strongBuy']}, buy {r['buy']}, "
            f"hold {r['hold']}, sell {r['sell']}, strong sell {r['strongSell']}"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Tavily tool (web search)
# ---------------------------------------------------------------------------

def search_stock_news(query: str, max_results: int = 5) -> str:
    """Search the web for recent news. Pass a focused query like
    'NVIDIA NVDA stock news earnings' and get back headlines with snippets."""
    resp = requests.post(
        TAVILY_SEARCH_URL,
        json={
            "api_key": TAVILY_API_KEY,
            "query": query,
            "max_results": max_results,
            "topic": "news",       # bias toward recent news sources
            "days": 14,            # last two weeks
        },
        timeout=TIMEOUT,
    )
    if resp.status_code == 401:
        raise RuntimeError("Tavily rejected the API key (401). Check TAVILY_API_KEY in .env.")
    resp.raise_for_status()
    results = resp.json().get("results", [])
    if not results:
        return f"No recent news found for query: '{query}'."

    lines = [f"Recent news for '{query}':"]
    for i, r in enumerate(results, 1):
        published = f" ({r['published_date']})" if r.get("published_date") else ""
        snippet = (r.get("content") or "")[:300]
        lines.append(f"\n{i}. {r.get('title', 'Untitled')}{published}\n"
                     f"   Source: {r.get('url', 'n/a')}\n"
                     f"   {snippet}")
    return "\n".join(lines)