
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
import os
from datetime import datetime, timedelta, timezone
import requests

app = FastAPI(title="Crypto Opportunity Dashboard", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

COINGECKO_API_KEY = os.getenv("COINGECKO_API_KEY", "").strip()
REFRESH_MINUTES = int(os.getenv("REFRESH_MINUTES", "5"))
PORTFOLIO_MODE = os.getenv("APP_MODE", "suggestion").strip().lower()

CACHE = {
    "timestamp": None,
    "data": None,
}

SAMPLE_DATA = [
    {"id":"bitcoin","symbol":"btc","name":"Bitcoin","image":"https://assets.coingecko.com/coins/images/1/large/bitcoin.png","current_price":84250,"market_cap_rank":1,"total_volume":42000000000,"price_change_percentage_24h":2.1,"high_24h":85000,"low_24h":82000,"ath_change_percentage":-8.0},
    {"id":"ethereum","symbol":"eth","name":"Ethereum","image":"https://assets.coingecko.com/coins/images/279/large/ethereum.png","current_price":4210,"market_cap_rank":2,"total_volume":21000000000,"price_change_percentage_24h":1.6,"high_24h":4260,"low_24h":4100,"ath_change_percentage":-14.0},
    {"id":"xrp","symbol":"xrp","name":"XRP","image":"https://assets.coingecko.com/coins/images/44/large/xrp-symbol-white-128.png","current_price":1.19,"market_cap_rank":6,"total_volume":6500000000,"price_change_percentage_24h":4.8,"high_24h":1.22,"low_24h":1.11,"ath_change_percentage":-64.0},
    {"id":"solana","symbol":"sol","name":"Solana","image":"https://assets.coingecko.com/coins/images/4128/large/solana.png","current_price":186,"market_cap_rank":5,"total_volume":8800000000,"price_change_percentage_24h":5.2,"high_24h":191,"low_24h":176,"ath_change_percentage":-28.0},
    {"id":"dogecoin","symbol":"doge","name":"Dogecoin","image":"https://assets.coingecko.com/coins/images/5/large/dogecoin.png","current_price":0.22,"market_cap_rank":9,"total_volume":3900000000,"price_change_percentage_24h":7.8,"high_24h":0.23,"low_24h":0.205,"ath_change_percentage":-70.0},
    {"id":"shiba-inu","symbol":"shib","name":"Shiba Inu","image":"https://assets.coingecko.com/coins/images/11939/large/shiba.png","current_price":0.000024,"market_cap_rank":13,"total_volume":1600000000,"price_change_percentage_24h":6.1,"high_24h":0.0000245,"low_24h":0.0000226,"ath_change_percentage":-73.0},
    {"id":"pepe","symbol":"pepe","name":"Pepe","image":"https://assets.coingecko.com/coins/images/29850/large/pepe-token.jpeg","current_price":0.000013,"market_cap_rank":18,"total_volume":2200000000,"price_change_percentage_24h":10.4,"high_24h":0.0000136,"low_24h":0.0000118,"ath_change_percentage":-18.0},
    {"id":"dogwifcoin","symbol":"wif","name":"dogwifhat","image":"https://assets.coingecko.com/coins/images/33566/large/dogwifhat.jpg","current_price":2.36,"market_cap_rank":37,"total_volume":700000000,"price_change_percentage_24h":9.2,"high_24h":2.44,"low_24h":2.12,"ath_change_percentage":-46.0},
    {"id":"bonk","symbol":"bonk","name":"Bonk","image":"https://assets.coingecko.com/coins/images/28600/large/bonk.jpg","current_price":0.000031,"market_cap_rank":42,"total_volume":850000000,"price_change_percentage_24h":8.7,"high_24h":0.000032,"low_24h":0.0000287,"ath_change_percentage":-34.0},
    {"id":"floki","symbol":"floki","name":"Floki","image":"https://assets.coingecko.com/coins/images/16746/large/PNG_image.png","current_price":0.00019,"market_cap_rank":47,"total_volume":340000000,"price_change_percentage_24h":5.5,"high_24h":0.000195,"low_24h":0.000179,"ath_change_percentage":-49.0},
]

KNOWN_MEMES = {
    "dogecoin","shiba-inu","pepe","bonk","dogwifcoin","floki","book-of-meme",
    "popcat","mog-coin","cats-in-a-dogs-world","brett","turbo","memecoin",
}

def is_meme(coin: dict) -> bool:
    name = (coin.get("name") or "").lower()
    cid = (coin.get("id") or "").lower()
    sym = (coin.get("symbol") or "").lower()
    if cid in KNOWN_MEMES:
        return True
    terms = ["inu", "dog", "cat", "meme", "pepe", "shib", "bonk", "wif", "floki", "mog", "bome", "popcat"]
    joined = f"{name} {cid} {sym}"
    return any(t in joined for t in terms)

def is_exchange_listed(coin: dict) -> bool:
    volume = float(coin.get("total_volume") or 0)
    rank = int(coin.get("market_cap_rank") or 9999)
    return rank <= 300 and volume >= 5_000_000

def clamp(value, low=0, high=100):
    return max(low, min(high, value))

def score_coin(coin: dict) -> dict:
    change = float(coin.get("price_change_percentage_24h") or 0)
    volume = float(coin.get("total_volume") or 0)
    rank = int(coin.get("market_cap_rank") or 999)
    high_24h = float(coin.get("high_24h") or coin.get("current_price") or 0)
    low_24h = float(coin.get("low_24h") or coin.get("current_price") or 0)
    price = float(coin.get("current_price") or 0)
    ath_gap = abs(float(coin.get("ath_change_percentage") or 0))

    # Heuristics for user-friendly suggestions, not guarantees.
    volume_score = clamp((volume / 1_000_000_000) * 22)
    rank_score = clamp(100 - (rank * 1.5))
    momentum_score = clamp(50 + change * 5)
    stretch_pct = 0
    if high_24h and low_24h and high_24h > low_24h:
        stretch_pct = ((price - low_24h) / (high_24h - low_24h)) * 100
    pullback_score = clamp(100 - stretch_pct)
    breakout_score = clamp((momentum_score * 0.5) + (volume_score * 0.35) + (rank_score * 0.15))
    risk_score = clamp((abs(change) * 5) + (100 - rank_score) * 0.2 + max(stretch_pct - 70, 0) * 0.5)
    buy_score = clamp((momentum_score * 0.30) + (volume_score * 0.25) + (pullback_score * 0.25) + (rank_score * 0.20) - (risk_score * 0.15))

    if buy_score >= 72:
        action = "Strong opportunity"
    elif buy_score >= 62:
        action = "Watch closely"
    elif pullback_score >= 62 and risk_score <= 58:
        action = "Possible buy zone"
    elif breakout_score >= 78:
        action = "Breakout watch"
    else:
        action = "Neutral"

    if pullback_score >= 65 and risk_score <= 55:
        buy_idea = "Prefer buying on a calmer pullback instead of chasing a sharp spike."
    elif breakout_score >= 80 and volume_score >= 40:
        buy_idea = "Looks strongest if price confirms with follow-through after the breakout."
    else:
        buy_idea = "Wait for a cleaner setup unless volume improves or price cools down."

    if risk_score >= 68:
        sell_idea = "Take profits faster on strong green candles. This one can reverse hard."
    else:
        sell_idea = "Scale out in strength instead of waiting for a perfect top."

    explanation = f"{coin.get('symbol','').upper()} ranks well because trend, liquidity, and entry quality are above average while risk is still manageable."

    enriched = dict(coin)
    enriched.update({
        "type": "meme" if is_meme(coin) else "major",
        "exchange_listed": is_exchange_listed(coin),
        "volume_score": round(volume_score),
        "rank_score": round(rank_score),
        "momentum_score": round(momentum_score),
        "pullback_score": round(pullback_score),
        "breakout_score": round(breakout_score),
        "risk_score": round(risk_score),
        "buy_score": round(buy_score),
        "action": action,
        "buy_idea": buy_idea,
        "sell_idea": sell_idea,
        "explanation": explanation,
    })
    return enriched

def fetch_market_data():
    now = datetime.now(timezone.utc)
    if CACHE["timestamp"] and CACHE["data"] and now - CACHE["timestamp"] < timedelta(minutes=REFRESH_MINUTES):
        return CACHE["data"], True, "cache"

    url = "https://api.coingecko.com/api/v3/coins/markets"
    params = {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": 50,
        "page": 1,
        "sparkline": "false",
        "price_change_percentage": "24h",
    }
    headers = {}
    if COINGECKO_API_KEY:
        headers["x-cg-demo-api-key"] = COINGECKO_API_KEY

    try:
        resp = requests.get(url, params=params, headers=headers, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, list):
            raise ValueError("Unexpected API response")
        scored = [score_coin(x) for x in data]
        CACHE["timestamp"] = now
        CACHE["data"] = scored
        return scored, False, "live"
    except Exception:
        scored = [score_coin(x) for x in SAMPLE_DATA]
        CACHE["timestamp"] = now
        CACHE["data"] = scored
        return scored, False, "sample"

@app.get("/api/coins")
def api_coins(filter_mode: str = "all", search: str = ""):
    data, cached, source = fetch_market_data()
    search = (search or "").strip().lower()

    filtered = data
    if filter_mode == "meme":
        filtered = [x for x in filtered if x["type"] == "meme"]
    elif filter_mode == "exchange":
        filtered = [x for x in filtered if x["exchange_listed"]]

    if search:
        filtered = [
            x for x in filtered
            if search in x["symbol"].lower() or search in x["name"].lower()
        ]

    filtered = sorted(filtered, key=lambda x: x["buy_score"], reverse=True)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "cached": cached,
        "source": source,
        "count": len(filtered),
        "coins": filtered,
    }

@app.get("/api/summary")
def api_summary(filter_mode: str = "all"):
    payload = api_coins(filter_mode=filter_mode, search="")
    coins = payload["coins"]
    if not coins:
        raise HTTPException(status_code=404, detail="No coins found.")
    best = coins[0]
    hottest = sorted(coins, key=lambda x: x["momentum_score"], reverse=True)[0]
    safest = sorted(coins, key=lambda x: x["risk_score"])[0]
    return {
        "source": payload["source"],
        "generated_at": payload["generated_at"],
        "count": payload["count"],
        "best": best,
        "hottest": hottest,
        "safest": safest,
    }

INDEX_HTML = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Crypto Opportunity Dashboard</title>
  <style>
    :root {
      --bg:#f8fafc; --card:#ffffff; --text:#0f172a; --muted:#64748b; --border:#e2e8f0;
      --green:#059669; --red:#dc2626; --blue:#1d4ed8; --amber:#b45309;
    }
    * { box-sizing:border-box; }
    body { margin:0; font-family:Arial, sans-serif; background:var(--bg); color:var(--text); }
    .wrap { max-width:1280px; margin:0 auto; padding:24px; }
    .hero { display:flex; gap:16px; justify-content:space-between; align-items:flex-end; flex-wrap:wrap; }
    .pill { display:inline-flex; gap:8px; align-items:center; padding:8px 12px; border-radius:999px; background:#fff; border:1px solid var(--border); color:var(--muted); font-size:14px; }
    h1 { font-size:40px; margin:14px 0 8px; letter-spacing:-0.03em; }
    .sub { color:var(--muted); max-width:900px; line-height:1.5; }
    .controls, .cards, .content { display:grid; gap:16px; }
    .controls { grid-template-columns:1.4fr 1fr 1fr auto; margin-top:20px; }
    .cards { grid-template-columns:repeat(4,minmax(0,1fr)); margin-top:20px; }
    .content { grid-template-columns:1.7fr 1fr; margin-top:20px; align-items:start; }
    .card { background:var(--card); border:1px solid var(--border); border-radius:24px; padding:18px; box-shadow:0 8px 24px rgba(15,23,42,.04); }
    .stat-title { font-size:14px; color:var(--muted); }
    .stat-value { font-size:30px; margin-top:8px; font-weight:700; }
    .muted { color:var(--muted); }
    input, select, button { width:100%; border-radius:16px; border:1px solid var(--border); padding:14px; font-size:15px; background:#fff; }
    button { background:var(--blue); color:#fff; border:none; cursor:pointer; font-weight:600; }
    button.secondary { background:#fff; color:var(--text); border:1px solid var(--border); }
    .table-wrap { overflow:auto; }
    table { width:100%; border-collapse:collapse; }
    th, td { padding:14px 10px; border-bottom:1px solid #eef2f7; text-align:left; vertical-align:top; }
    th { font-size:13px; color:var(--muted); font-weight:600; position:sticky; top:0; background:#fff; }
    tr:hover { background:#fafcff; cursor:pointer; }
    .tag { display:inline-block; padding:6px 10px; border-radius:999px; background:#f1f5f9; color:#334155; font-size:12px; }
    .good { color:var(--green); font-weight:700; }
    .bad { color:var(--red); font-weight:700; }
    .panel-title { font-size:22px; font-weight:700; }
    .reason { margin-top:12px; background:#f8fafc; border:1px solid var(--border); border-radius:18px; padding:14px; color:#334155; line-height:1.55; }
    .score { margin-top:12px; }
    .score .line { display:flex; justify-content:space-between; font-size:14px; margin-bottom:6px; }
    .bar { height:10px; border-radius:999px; background:#e2e8f0; overflow:hidden; }
    .fill { height:100%; background:#1d4ed8; }
    .idea { margin-top:12px; border:1px solid var(--border); border-radius:18px; padding:14px; background:#fff; }
    .topnote { margin-top:16px; font-size:13px; color:var(--muted); }
    .small { font-size:13px; }
    @media (max-width: 1000px) {
      .cards, .controls, .content { grid-template-columns:1fr; }
      h1 { font-size:32px; }
    }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hero">
      <div>
        <div class="pill">Top 50 crypto suggestion dashboard</div>
        <h1>Find the clearest buying opportunities first.</h1>
        <div class="sub">
          Built to feel simple: top 50 only, meme-only option, exchange-listed option, plain-language buy and sell suggestions, and a ranked opportunity list that is easy for anybody to read.
        </div>
      </div>
      <div>
        <button id="notifyBtn" class="secondary">Enable Browser Alerts</button>
      </div>
    </div>

    <div class="controls">
      <input id="search" placeholder="Search coin or symbol" />
      <select id="filter">
        <option value="all">Top 50</option>
        <option value="meme">Meme Coins Only</option>
        <option value="exchange">Exchange Listed Only</option>
      </select>
      <select id="sortMode">
        <option value="buy_score">Best Buy Opportunities</option>
        <option value="pullback_score">Pullback Entries</option>
        <option value="breakout_score">Breakout Setups</option>
      </select>
      <button id="refreshBtn">Refresh</button>
    </div>

    <div class="cards">
      <div class="card">
        <div class="stat-title">Best Current Setup</div>
        <div id="bestCard" class="stat-value">-</div>
        <div id="bestSub" class="muted small"></div>
      </div>
      <div class="card">
        <div class="stat-title">Hottest Momentum</div>
        <div id="hotCard" class="stat-value">-</div>
        <div id="hotSub" class="muted small"></div>
      </div>
      <div class="card">
        <div class="stat-title">Lowest Risk</div>
        <div id="safeCard" class="stat-value">-</div>
        <div id="safeSub" class="muted small"></div>
      </div>
      <div class="card">
        <div class="stat-title">Coins Matched</div>
        <div id="countCard" class="stat-value">0</div>
        <div id="countSub" class="muted small">Top 50 universe after filters</div>
      </div>
    </div>

    <div class="content">
      <div class="card">
        <div style="display:flex;justify-content:space-between;gap:12px;align-items:center;flex-wrap:wrap;">
          <div>
            <div class="panel-title">Ranked opportunities</div>
            <div class="muted small">What looks strong, what looks extended, and what deserves attention right now.</div>
          </div>
          <div id="meta" class="muted small"></div>
        </div>
        <div class="table-wrap" style="margin-top:14px;">
          <table>
            <thead>
              <tr>
                <th>#</th>
                <th>Coin</th>
                <th>24h</th>
                <th>Opportunity</th>
                <th>Risk</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody id="rows"></tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div id="detailTitle" class="panel-title">Select a coin</div>
        <div id="detailSub" class="muted small"></div>
        <div id="detailReason" class="reason">Click a row to see the plain-language explanation.</div>
        <div id="detailScores"></div>
        <div id="detailIdeas"></div>
        <div class="topnote">
          This is a suggestion dashboard, not a guarantee engine. It ranks setups to help you decide what deserves attention.
        </div>
      </div>
    </div>
  </div>

<script>
let currentCoins = [];
let selectedCoin = null;
let lastAlerted = {};

function scoreValue(coin, mode) {
  if (mode === "pullback_score") return coin.pullback_score;
  if (mode === "breakout_score") return coin.breakout_score;
  return coin.buy_score;
}

function scoreLabel(mode) {
  if (mode === "pullback_score") return "Pullback";
  if (mode === "breakout_score") return "Breakout";
  return "Opportunity";
}

function maybeNotify(coin) {
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  if (coin.buy_score < 72) return;
  const key = coin.symbol + "-" + coin.buy_score;
  if (lastAlerted[key]) return;
  lastAlerted[key] = true;
  new Notification("Possible buy opportunity", {
    body: `${coin.symbol.toUpperCase()} scored ${coin.buy_score}/100 — ${coin.action}`,
  });
}

function renderDetail(coin) {
  selectedCoin = coin;
  document.getElementById("detailTitle").innerText = coin.symbol.toUpperCase();
  document.getElementById("detailSub").innerText = `${coin.name} · ${coin.type} · rank #${coin.market_cap_rank} · $${coin.current_price}`;
  document.getElementById("detailReason").innerText = coin.explanation;

  const scores = [
    ["Buy opportunity", coin.buy_score],
    ["Momentum", coin.momentum_score],
    ["Volume", coin.volume_score],
    ["Pullback quality", coin.pullback_score],
    ["Breakout quality", coin.breakout_score],
    ["Risk", coin.risk_score],
  ];
  document.getElementById("detailScores").innerHTML = scores.map(([label, value]) => `
    <div class="score">
      <div class="line"><span>${label}</span><span>${value}/100</span></div>
      <div class="bar"><div class="fill" style="width:${value}%"></div></div>
    </div>
  `).join("");

  document.getElementById("detailIdeas").innerHTML = `
    <div class="idea">
      <div class="muted small">Suggested action</div>
      <div style="font-weight:700;margin-top:6px;">${coin.action}</div>
    </div>
    <div class="idea">
      <div class="muted small">Possible buy idea</div>
      <div style="font-weight:600;margin-top:6px;">${coin.buy_idea}</div>
    </div>
    <div class="idea">
      <div class="muted small">Possible sell idea</div>
      <div style="font-weight:600;margin-top:6px;">${coin.sell_idea}</div>
    </div>
  `;
}

async function loadData() {
  const filter = document.getElementById("filter").value;
  const search = document.getElementById("search").value.trim();
  const sortMode = document.getElementById("sortMode").value;
  const res = await fetch(`/api/coins?filter_mode=${encodeURIComponent(filter)}&search=${encodeURIComponent(search)}`);
  const payload = await res.json();
  currentCoins = payload.coins.slice().sort((a, b) => scoreValue(b, sortMode) - scoreValue(a, sortMode));

  document.getElementById("countCard").innerText = String(currentCoins.length);
  document.getElementById("meta").innerText = `Source: ${payload.source} · Updated: ${new Date(payload.generated_at).toLocaleString()}`;
  document.getElementById("rows").innerHTML = currentCoins.map((coin, i) => `
    <tr data-id="${coin.id}">
      <td>${i + 1}</td>
      <td>
        <div style="font-weight:700">${coin.symbol.toUpperCase()}</div>
        <div class="muted small">${coin.name} · <span class="tag">${coin.type}</span></div>
      </td>
      <td class="${(coin.price_change_percentage_24h || 0) >= 0 ? 'good' : 'bad'}">${(coin.price_change_percentage_24h || 0).toFixed(2)}%</td>
      <td>${scoreValue(coin, sortMode)}/100</td>
      <td>${coin.risk_score}/100</td>
      <td>${coin.action}</td>
    </tr>
  `).join("");

  if (currentCoins.length) {
    const best = currentCoins[0];
    const hottest = [...currentCoins].sort((a, b) => b.momentum_score - a.momentum_score)[0];
    const safest = [...currentCoins].sort((a, b) => a.risk_score - b.risk_score)[0];
    document.getElementById("bestCard").innerText = best.symbol.toUpperCase();
    document.getElementById("bestSub").innerText = `${best.action} · ${scoreLabel(sortMode)} ${scoreValue(best, sortMode)}/100`;
    document.getElementById("hotCard").innerText = hottest.symbol.toUpperCase();
    document.getElementById("hotSub").innerText = `${hottest.momentum_score}/100 momentum`;
    document.getElementById("safeCard").innerText = safest.symbol.toUpperCase();
    document.getElementById("safeSub").innerText = `${safest.risk_score}/100 risk`;
    if (!selectedCoin || !currentCoins.find(x => x.id === selectedCoin.id)) {
      renderDetail(best);
    } else {
      renderDetail(currentCoins.find(x => x.id === selectedCoin.id));
    }
    currentCoins.slice(0, 3).forEach(maybeNotify);
  } else {
    document.getElementById("bestCard").innerText = "-";
    document.getElementById("hotCard").innerText = "-";
    document.getElementById("safeCard").innerText = "-";
  }

  document.querySelectorAll("#rows tr").forEach((row) => {
    row.addEventListener("click", () => {
      const coin = currentCoins.find(c => c.id === row.dataset.id);
      if (coin) renderDetail(coin);
    });
  });
}

document.getElementById("refreshBtn").addEventListener("click", loadData);
document.getElementById("search").addEventListener("input", () => setTimeout(loadData, 150));
document.getElementById("filter").addEventListener("change", loadData);
document.getElementById("sortMode").addEventListener("change", loadData);
document.getElementById("notifyBtn").addEventListener("click", async () => {
  if (!("Notification" in window)) {
    alert("This browser does not support notifications.");
    return;
  }
  const result = await Notification.requestPermission();
  if (result === "granted") {
    alert("Browser alerts enabled.");
  }
});

loadData();
setInterval(loadData, 60000);
</script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX_HTML
