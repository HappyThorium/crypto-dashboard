# Crypto Opportunity Dashboard

This is the running version of the **suggestion dashboard**:
- scans the top 50 coins
- supports **Top 50**, **Meme Coins Only**, and **Exchange Listed Only**
- ranks coins by **buy opportunity**
- shows **plain-language buy and sell ideas**
- refreshes automatically every minute in the browser
- can use **live CoinGecko market data**
- falls back to sample data if the API is unavailable

## What it does
This is a **suggestion page**, not an auto-trader.
It helps you see which coins deserve attention first.

## What it does not do yet
- no exchange connection
- no real trading
- no guaranteed profits
- no automatic buying or selling

## Local run

### Windows
1. Open Command Prompt inside this folder
2. Run:
   pip install -r requirements.txt
3. Optional: set a CoinGecko demo API key:
   set COINGECKO_API_KEY=your_key_here
4. Start:
   python -m uvicorn app:app --reload
5. Open:
   http://127.0.0.1:8000/

### Mac / Linux
1. Open Terminal in this folder
2. Run:
   pip install -r requirements.txt
3. Optional:
   export COINGECKO_API_KEY=your_key_here
4. Start:
   python -m uvicorn app:app --reload
5. Open:
   http://127.0.0.1:8000/

## CoinGecko key
CoinGecko's docs show the Demo API uses the `/coins/markets` endpoint and accepts the `x-cg-demo-api-key` header. Their docs also say API keys are set up from the developer dashboard. citeturn972177search4turn972177search2

You can run this without a key, but depending on API limits it may fall back to sample data.

## Render deploy
1. Put these files in a GitHub repo
2. Create a new Blueprint deploy on Render
3. Add `COINGECKO_API_KEY` in environment variables
4. Deploy

## Next best upgrade
- better classification of meme coins
- saved alerts
- Telegram/email notifications
- manual trading integration later
